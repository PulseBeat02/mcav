/*
 * This file is part of mcav, a media playback library for Java
 * Copyright (C) Brandon Li <https://brandonli.me/>
 *
 * This program is free software: you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation, either version 3 of the License, or
 * (at your option) any later version.
 *
 * This program is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 * GNU General Public License for more details.
 *
 * You should have received a copy of the GNU General Public License
 * along with this program.  If not, see <https://www.gnu.org/licenses/>.
 */
package me.brandonli.mcav.bukkit.media.mcv2;

import static java.util.Objects.requireNonNull;

import com.google.common.base.Preconditions;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.OptionalInt;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import me.brandonli.mcav.bukkit.BukkitModule;
import me.brandonli.mcav.bukkit.media.map.MapLayout;
import me.brandonli.mcav.bukkit.media.map.MapPacketFactory;
import me.brandonli.mcav.bukkit.media.map.MapTilePatch;
import me.brandonli.mcav.bukkit.media.mcv2.Mcv2Decoder.Frame;
import me.brandonli.mcav.bukkit.media.mcv2.transport.MapAlphabet;
import me.brandonli.mcav.bukkit.media.mcv2.transport.TransportPages;
import me.brandonli.mcav.bukkit.utils.PacketUtils;
import org.bukkit.Bukkit;
import org.bukkit.Location;
import org.bukkit.World;
import org.bukkit.block.BlockFace;
import org.bukkit.entity.ItemFrame;
import org.bukkit.entity.Player;
import org.bukkit.plugin.Plugin;
import org.bukkit.scheduler.BukkitScheduler;
import org.bukkit.scheduler.BukkitTask;
import org.checkerframework.checker.nullness.qual.Nullable;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

/**
 * Delivers encoded MCV2 frames to the viewers of a screen who can decode them.
 *
 * <p>{@link #update()} sorts the viewers by what their client reported for the pack: a viewer whose pack loaded is
 * first shown the page frames and their team on the main thread. Its link starts closed and receives no frames
 * until 120 ticks after the pack loaded and 11 ticks after every valid page and wall frame is first seen tracked.
 * Opening sends the anchors, opens the link and requests one keyframe; losing tracking closes the link until both
 * gates hold again. Every other viewer is returned, to be shown the dithered maps instead.
 * {@link #send(byte[])} sends one frame's pages on the page maps, and with a keyframe the anchors too, to the viewers
 * that were shown the screen, each through its own {@link Mcv2Link}: a viewer whose connection falls behind misses
 * frames until one it can decode comes with its backlog under the configuration's limit, and the others are not held
 * back. The two may be called from any thread, but not concurrently with each other.
 *
 * <p>The channel owns its hidden page-frame screen and per-viewer links, but does not register or unregister
 * the caller-owned pack tracker. Open and close on the main thread; stop frame delivery before closing. Serialize
 * update, send and keyframe-request consumption. A successful send records a delivery attempt, not a client decode
 * acknowledgment, and can succeed when no viewers are currently eligible.
 *
 * <p>While the channel is open, a viewer farther from the wall than their view distance, or in another world, receives
 * nothing: no frames, and no dithered maps either, as their client cannot see the wall. That holds while the dithered
 * maps stand in for the frames too, as the distances are still measured once the page frames are gone. Coming back, the
 * viewer is shown the screen again and starts on a keyframe. The distances are measured on the main thread once a
 * second; a viewer who is near goes out of range only 32 blocks farther, so one at the edge does not come and go.
 *
 * @since 1.0.0
 */
public final class Mcv2Channel {

  private static final Logger LOGGER = LoggerFactory.getLogger(Mcv2Channel.class);

  private static final int RANGE_MARGIN = 32;

  private static final int CHUNK_BLOCKS = 16;

  private static final long RANGE_TICKS = 20L;

  private static final int SNAPSHOT_TICKS = 11;

  private static final int FIRST_DRAW_DELAY_TICKS = 120;

  private static final int MAP_ORIGIN = 0;

  static final int NOT_SENT = -1;

  private final Mcv2Configuration configuration;
  private final Mcv2Viewers viewers;
  private final Mcv2Screen screen;
  private final Mcv2KeyframeRequest keyframeRequest;

  private final Set<UUID> scheduled;
  private final Map<UUID, Mcv2Link> links;
  private final Set<UUID> away;
  private final Map<UUID, Long> sessions;
  private final Map<Mcv2Link, Map<ItemFrame, Integer>> trackingAges;

  private volatile Map<UUID, Mcv2Link> recipients;
  private volatile Set<UUID> farAway;
  private @Nullable BukkitTask ranging;
  private @Nullable BukkitTask tracking;

  /**
   * Creates a channel.
   *
   * @param configuration the screen
   * @param viewers       who has the pack loaded
   * @throws NullPointerException if configuration or viewers is null
   * @since 1.0.0
   */
  public Mcv2Channel(final Mcv2Configuration configuration, final Mcv2Viewers viewers) {
    this(configuration, viewers, new Mcv2Screen(configuration));
  }

  Mcv2Channel(final Mcv2Configuration configuration, final Mcv2Viewers viewers, final Mcv2Screen screen) {
    Preconditions.checkNotNull(configuration, "Configuration must not be null!");
    Preconditions.checkNotNull(viewers, "Viewers must not be null!");
    Preconditions.checkNotNull(screen, "Screen must not be null!");

    this.configuration = configuration;
    this.viewers = viewers;
    this.screen = screen;
    this.scheduled = ConcurrentHashMap.newKeySet();
    this.links = new ConcurrentHashMap<>();
    this.away = ConcurrentHashMap.newKeySet();
    this.sessions = new ConcurrentHashMap<>();
    this.trackingAges = new ConcurrentHashMap<>();
    this.recipients = Map.of();
    this.farAway = Set.of();
    this.keyframeRequest = new Mcv2KeyframeRequest();
  }

  /**
   * Builds the screen and starts checking frame tracking each tick. Starts measuring how far the viewers are from
   * the wall unless the channel still measures them since the dithered maps took the page frames' place.
   * Call on the main thread.
   *
   * @throws IllegalStateException if the screen is already built or no plugin has been injected
   * @throws NullPointerException  if the origin no longer resolves to a world
   * @since 1.0.0
   */
  public void open() {
    this.screen.build();

    final Plugin plugin = BukkitModule.getPlugin();
    final BukkitScheduler scheduler = Bukkit.getScheduler();
    if (this.tracking == null) {
      this.tracking = scheduler.runTaskTimer(plugin, this::checkTracking, 1L, 1L);
    }

    if (this.ranging == null) {
      this.measureRange();
      this.ranging = scheduler.runTaskTimer(plugin, this::measureRange, RANGE_TICKS, RANGE_TICKS);
    }
  }

  /**
   * Removes the screen's page frames and stops checking tracking and measuring the viewers' distances.
   * Call on the main thread.
   *
   * <p>The screen's maps keep their anchors: clear them with {@link Mcv2PackServer.Lease#clearMaps()} before the lease is
   * closed, or a screen that later takes the lease's stream id is drawn over them.
   *
   * @since 1.0.0
   */
  public void close() {
    final BukkitTask task = this.ranging;
    if (task != null) {
      task.cancel();
      this.ranging = null;
    }

    this.removeFrames();
    this.farAway = Set.of();
  }

  void removeFrames() {
    final @Nullable BukkitTask task = this.tracking;
    if (task != null) {
      task.cancel();
      this.tracking = null;
    }

    this.trackingAges.clear();
    final Collection<Mcv2Link> viewerLinks = this.links.values();
    viewerLinks.forEach(Mcv2Link::close);
    this.screen.remove();
    this.scheduled.clear();
    this.links.clear();
    this.recipients = Map.of();
  }

  Set<UUID> near(final Collection<UUID> viewers) {
    final Set<UUID> near = new HashSet<>(viewers);
    near.removeAll(this.farAway);
    return near;
  }

  void checkTracking() {
    // A link that another thread removed during a check may have left its ages behind.
    final Set<Mcv2Link> agedLinks = this.trackingAges.keySet();
    final Collection<Mcv2Link> viewerLinks = this.links.values();
    agedLinks.retainAll(viewerLinks);

    final int tick = Bukkit.getCurrentTick();
    final List<ItemFrame> pageFrames = this.screen.getFrames();
    final List<ItemFrame> wallFrames = this.screen.getWallFrames();
    final List<ItemFrame> frames = new ArrayList<>(pageFrames);
    frames.addAll(wallFrames);
    for (final Map.Entry<UUID, Mcv2Link> entry : this.links.entrySet()) {
      final UUID viewer = entry.getKey();
      final Mcv2Link link = entry.getValue();
      this.checkTracking(viewer, link, frames, tick);
    }
  }

  private void checkTracking(final UUID viewer, final Mcv2Link link, final List<ItemFrame> frames, final int tick) {
    final @Nullable Player player = Bukkit.getPlayer(viewer);
    if (player == null) {
      link.close();
      this.trackingAges.remove(link);
      return;
    }

    final Map<ItemFrame, Integer> ages = this.trackingAges.computeIfAbsent(link, _ -> new HashMap<>());
    this.recordTracking(player, frames, ages, tick);

    if (!this.hasSnapshot(frames, ages, tick)) {
      link.close();
      return;
    }

    if (link.isOpen() || !this.hasFirstDrawDelayPassed(viewer, tick) || !this.isCurrentLink(viewer, link)) {
      return;
    }

    final List<MapTilePatch> anchors = this.screen.getAnchors();
    MapPacketFactory.send(List.of(viewer), anchors);
    link.open();
    this.keyframeRequest.request();
  }

  private void recordTracking(final Player player, final List<ItemFrame> frames, final Map<ItemFrame, Integer> ages, final int tick) {
    for (final ItemFrame frame : frames) {
      if (frame.isValid() && frame.isTrackedBy(player)) {
        ages.putIfAbsent(frame, tick);
      } else {
        ages.remove(frame);
      }
    }
  }

  private boolean hasSnapshot(final List<ItemFrame> frames, final Map<ItemFrame, Integer> ages, final int tick) {
    for (final ItemFrame frame : frames) {
      if (frame.isValid() && !this.hasSnapshot(frame, ages, tick)) {
        return false;
      }
    }

    return true;
  }

  private boolean hasSnapshot(final ItemFrame frame, final Map<ItemFrame, Integer> ages, final int tick) {
    final @Nullable Integer firstTracked = ages.get(frame);
    return firstTracked != null && tick - firstTracked >= SNAPSHOT_TICKS;
  }

  private boolean hasFirstDrawDelayPassed(final UUID viewer, final int tick) {
    final OptionalInt loadTick = this.viewers.findLoadTick(viewer);
    return loadTick.isPresent() && tick - loadTick.getAsInt() >= FIRST_DRAW_DELAY_TICKS;
  }

  private boolean isCurrentLink(final UUID viewer, final Mcv2Link link) {
    // Another thread may remove or replace the link during a check.
    final @Nullable Mcv2Link current = this.links.get(viewer);
    return current == link;
  }

  void measureRange() {
    final Set<UUID> before = this.farAway;
    final Set<UUID> far = new HashSet<>();
    for (final UUID viewer : this.configuration.getViewers()) {
      final Player player = Bukkit.getPlayer(viewer);
      final int margin = before.contains(viewer) ? 0 : RANGE_MARGIN;
      if (player != null && this.isFarAway(player, margin)) {
        far.add(viewer);
      }
    }

    this.farAway = Set.copyOf(far);
  }

  private boolean isFarAway(final Player player, final int margin) {
    final int viewDistance = player.getViewDistance();
    if (viewDistance <= 0) {
      return false;
    }

    // Bukkit throws if the location's world has unloaded.
    final Location origin = this.configuration.getOrigin();
    final World wall = requireNonNull(origin.getWorld(), "A screen's origin is in a world!");
    final World world = player.getWorld();
    final UUID wallId = wall.getUID();
    final UUID worldId = world.getUID();
    if (!wallId.equals(worldId)) {
      return true;
    }

    final double reach = (double) viewDistance * CHUNK_BLOCKS + margin;
    return this.distanceToWall(player.getLocation()) > reach;
  }

  private double distanceToWall(final Location location) {
    final Location origin = this.configuration.getOrigin();
    final BlockFace right = this.configuration.getRight();
    final int span = this.configuration.getColumns() - 1;
    final int firstX = origin.getBlockX();
    final int lastX = firstX + right.getModX() * span;
    final int firstZ = origin.getBlockZ();
    final int lastZ = firstZ + right.getModZ() * span;
    final double lowX = Math.min(firstX, lastX);
    final double highX = (double) Math.max(firstX, lastX) + 1;
    final double bottomY = origin.getBlockY() - (this.configuration.getRows() - 1);
    final double topY = origin.getBlockY() + 1;
    final double lowZ = Math.min(firstZ, lastZ);
    final double highZ = (double) Math.max(firstZ, lastZ) + 1;
    final double outsideX = this.distanceOutside(location.getX(), lowX, highX);
    final double outsideY = this.distanceOutside(location.getY(), bottomY, topY);
    final double outsideZ = this.distanceOutside(location.getZ(), lowZ, highZ);
    return Math.sqrt(outsideX * outsideX + outsideY * outsideY + outsideZ * outsideZ);
  }

  private double distanceOutside(final double coordinate, final double low, final double high) {
    return Math.max(0, Math.max(low - coordinate, coordinate - high));
  }

  /**
   * Sorts the configured viewers, and schedules showing the screen to those whose pack just loaded. A viewer too far
   * from the wall to see it is in neither group. A viewer no longer configured is shown the screen no more: their link
   * is retired, and the page frames are hidden from them on the main thread.
   *
   * @return the viewers who do not receive frames and should be shown the dithered maps
   * @throws IllegalStateException if showing a new viewer requires scheduling before a plugin has been injected
   * @since 1.0.0
   */
  public Set<UUID> update() {
    final Set<UUID> selected = new HashSet<>(this.configuration.getViewers());
    this.retireRemoved(selected);
    this.forgetEarlierSessions(selected);

    final Map<UUID, Mcv2Link> receiving = new HashMap<>();
    final Set<UUID> others = ConcurrentHashMap.newKeySet();
    final Set<UUID> far = this.farAway;
    for (final UUID viewer : selected) {
      this.sortViewer(viewer, far, receiving, others);
    }

    this.recipients = Collections.unmodifiableMap(receiving);

    return others;
  }

  private void sortViewer(final UUID viewer, final Set<UUID> far, final Map<UUID, Mcv2Link> receiving, final Set<UUID> others) {
    final Mcv2Link link = this.links.get(viewer);
    if (far.contains(viewer)) {
      // Not hidden: hiding removes the scoreboard team shared by every screen shown to this viewer.
      this.scheduled.remove(viewer);

      if (this.removeLink(viewer) != null) {
        this.away.add(viewer);
      }
    } else if (!this.viewers.isLoaded(viewer)) {
      others.add(viewer);
      this.scheduled.remove(viewer);

      if (this.removeLink(viewer) != null) {
        final BukkitScheduler scheduler = Bukkit.getScheduler();
        final Plugin plugin = BukkitModule.getPlugin();
        scheduler.runTask(plugin, () -> this.hide(viewer));
      }
    } else if (link != null) {
      receiving.put(viewer, link);
    } else {
      others.add(viewer);

      if (this.scheduled.add(viewer)) {
        final BukkitScheduler scheduler = Bukkit.getScheduler();
        final Plugin plugin = BukkitModule.getPlugin();
        scheduler.runTask(plugin, () -> this.show(viewer));
      }
    }
  }

  private @Nullable Mcv2Link removeLink(final UUID viewer) {
    final @Nullable Mcv2Link link = this.links.remove(viewer);
    if (link != null) {
      link.close();
      this.trackingAges.remove(link);
    }

    return link;
  }

  private void retireRemoved(final Set<UUID> selected) {
    this.scheduled.removeIf(viewer -> !selected.contains(viewer));

    final Set<UUID> shown = new HashSet<>(this.links.keySet());
    shown.addAll(this.away);
    for (final UUID viewer : shown) {
      if (!selected.contains(viewer)) {
        this.removeLink(viewer);
        this.away.remove(viewer);
        final BukkitScheduler scheduler = Bukkit.getScheduler();
        final Plugin plugin = BukkitModule.getPlugin();
        scheduler.runTask(plugin, () -> this.hide(viewer));
      }
    }
  }

  private void forgetEarlierSessions(final Set<UUID> selected) {
    final Set<UUID> sessionViewers = this.sessions.keySet();
    sessionViewers.removeIf(viewer -> !selected.contains(viewer) || !this.links.containsKey(viewer));

    final Set<UUID> linked = new HashSet<>(this.links.keySet());
    for (final UUID viewer : linked) {
      final long current = this.viewers.getSession(viewer);
      final Long session = this.sessions.putIfAbsent(viewer, current);
      if (session != null && session != current) {
        this.scheduled.remove(viewer);
        this.removeLink(viewer);
        this.sessions.remove(viewer);
      }
    }
  }

  private void hide(final UUID viewer) {
    if (this.scheduled.contains(viewer)) {
      return;
    }

    final Player player = Bukkit.getPlayer(viewer);
    if (player != null) {
      this.screen.hide(player);
    }
  }

  void show(final UUID viewer) {
    final Player player = Bukkit.getPlayer(viewer);
    if (player == null || !this.canShow(viewer)) {
      this.scheduled.remove(viewer);
      return;
    }

    this.screen.show(player);

    final int unsent = this.configuration.getUnsentLimit();
    if (unsent > 0) {
      try {
        PacketUtils.limitUnsent(viewer, unsent);
      } catch (final RuntimeException exception) {
        // A closing epoll connection may reject this optional backlog limit.
        LOGGER.debug("The connection of viewer {} refused the limit of unsent bytes.", viewer, exception);
      }
    }

    final Mcv2Link link = new Mcv2Link(this.configuration.getBacklogLimit());
    this.links.put(viewer, link);

    // Publish before rechecking so an overlapping retirement can own the cleanup.
    if (!this.canShow(viewer)) {
      this.scheduled.remove(viewer);

      if (this.links.remove(viewer, link)) {
        this.screen.hide(player);
      }
    }
  }

  private boolean canShow(final UUID viewer) {
    final Collection<UUID> configured = this.configuration.getViewers();
    return (
      this.scheduled.contains(viewer) && configured.contains(viewer) && this.viewers.isLoaded(viewer) && !this.farAway.contains(viewer)
    );
  }

  /**
   * Asks for the next frame to be a keyframe.
   *
   * @since 1.0.0
   */
  public void requestKeyframe() {
    this.keyframeRequest.request();
  }

  /**
   * Takes a keyframe request: a viewer's link just opened, or a frame could not be sent.
   *
   * @return true if the next frame should be a keyframe
   * @since 1.0.0
   */
  public boolean takeKeyframeRequest() {
    return this.keyframeRequest.take();
  }

  boolean isKeyframeRequested() {
    return this.keyframeRequest.isRequested();
  }

  /**
   * Sends one frame to the viewers that were shown the screen and can take it, as one bundle: its pages on the page
   * maps, and with a keyframe the anchors, which the server's own map data may have overwritten. A viewer gets the
   * frame when its link admits it: the viewer can decode it and its connection is not over the backlog limit.
   *
   * @param frame the frame
   * @return the number of page-map color bytes per potential recipient, excluding anchors and packet overhead, or empty
   *         if the frame has more pages than its bank has slots (a keyframe the key bank's, a P frame the P bank's),
   *         in which case nothing is sent and the next frame is asked to be a keyframe
   * @throws IllegalArgumentException if the bytes are not a valid MCV2 frame
   * @throws NullPointerException     if {@code frame} is null
   * @since 1.0.0
   */
  public OptionalInt send(final byte[] frame) {
    Preconditions.checkNotNull(frame, "Frame must not be null!");

    final Frame header;
    final List<byte[]> pages;
    try {
      header = Mcv2Decoder.parse(frame);
      pages = TransportPages.makePages(header, this.configuration.getStreamId());
    } catch (final Mcv2Exception exception) {
      final String message = "Frame is not a valid MCV2 frame!";
      throw new IllegalArgumentException(message, exception);
    }

    final Mcv2SendEvent event = new Mcv2SendEvent();
    event.frameId = header.getFrameId();
    event.referenceId = header.getReferenceId();
    event.keyframe = header.isKeyframe();
    event.bytes = frame.length;

    final Mcv2FrameKind kind = header.isKeyframe() ? Mcv2FrameKind.KEYFRAME : Mcv2FrameKind.PREDICTED;
    if (pages.size() > this.getBankSlots(kind)) {
      this.keyframeRequest.request();
      event.colors = NOT_SENT;
      event.commit();

      return OptionalInt.empty();
    }

    final List<MapTilePatch> patches = this.createPatches(pages, kind, event);
    final List<MapPacketFactory.Bundle> bundles = MapPacketFactory.createBundles(patches);
    final long bytes = this.countBytes(bundles);
    this.offerFrame(header, kind, bytes, bundles, event);

    final int colors = event.colors;
    event.sent = System.currentTimeMillis();
    event.commit();

    return OptionalInt.of(colors);
  }

  private List<MapTilePatch> createPatches(final List<byte[]> pages, final Mcv2FrameKind kind, final Mcv2SendEvent event) {
    final List<MapTilePatch> patches = new ArrayList<>();
    final int firstMap = this.getFirstBankMap(kind);
    for (int page = 0; page < pages.size(); page++) {
      final byte[] mapColors = MapAlphabet.toMapColors(pages.get(page));
      event.colors += mapColors.length;
      final int rows = mapColors.length / MapLayout.MAP_SIZE;
      final int mapId = firstMap + page;
      patches.add(MapTilePatch.of(mapId, MAP_ORIGIN, MAP_ORIGIN, MapLayout.MAP_SIZE, rows, mapColors));
    }

    if (kind == Mcv2FrameKind.KEYFRAME) {
      patches.addAll(this.screen.getAnchors());
    }

    return patches;
  }

  private int getBankSlots(final Mcv2FrameKind kind) {
    return switch (kind) {
      case KEYFRAME -> this.configuration.getKeySlots();
      case PREDICTED -> this.configuration.getPredictedSlots();
    };
  }

  private int getFirstBankMap(final Mcv2FrameKind kind) {
    final int pageMap = this.configuration.getPageMap();
    return switch (kind) {
      case KEYFRAME -> pageMap;
      case PREDICTED -> pageMap + this.configuration.getKeySlots();
    };
  }

  private long countBytes(final List<MapPacketFactory.Bundle> bundles) {
    long bytes = 0;
    for (final MapPacketFactory.Bundle bundle : bundles) {
      bytes += bundle.getBytes();
    }

    return bytes;
  }

  private void offerFrame(
    final Frame header,
    final Mcv2FrameKind kind,
    final long bytes,
    final List<MapPacketFactory.Bundle> bundles,
    final Mcv2SendEvent event
  ) {
    for (final Map.Entry<UUID, Mcv2Link> recipient : this.recipients.entrySet()) {
      final UUID viewer = recipient.getKey();
      final Mcv2Link link = recipient.getValue();
      final long behind = link.getBehind();
      if (link.offer(header.getFrameId(), header.getReferenceId(), kind, bytes)) {
        event.sentTo++;
        this.sendBundles(viewer, link, bundles);
      } else if (link.getBehind() > behind) {
        event.behind++;
      } else {
        event.waiting++;
      }
      event.backlog = Math.max(event.backlog, link.getBacklog());
    }
  }

  private void sendBundles(final UUID viewer, final Mcv2Link link, final List<MapPacketFactory.Bundle> bundles) {
    for (final MapPacketFactory.Bundle bundle : bundles) {
      bundle.send(viewer, () -> link.releaseBacklog(bundle.getBytes()));
    }
  }

  /**
   * Returns the screen.
   *
   * @return the screen
   * @since 1.0.0
   */
  public Mcv2Screen getScreen() {
    return this.screen;
  }

  /**
   * Returns the configuration of the screen the channel sends to: its video size, stream id and viewers.
   *
   * @return the configuration
   * @since 1.0.0
   */
  public Mcv2Configuration getConfiguration() {
    return this.configuration;
  }

  /**
   * Returns the viewers that receive frames.
   *
   * @return the viewers shown the screen, as of the last {@link #update()}
   * @since 1.0.0
   */
  public Set<UUID> getRecipients() {
    return Set.copyOf(this.recipients.keySet());
  }

  /**
   * Returns the links of the viewers shown the screen: what each was sent, missed and has not yet written.
   *
   * @return the links by viewer, a live view
   * @since 1.0.0
   */
  public Map<UUID, Mcv2Link> getLinks() {
    return Collections.unmodifiableMap(this.links);
  }
}
