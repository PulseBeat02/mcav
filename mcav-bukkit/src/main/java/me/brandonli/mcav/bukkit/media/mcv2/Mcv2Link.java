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

import com.google.common.base.Preconditions;
import java.util.concurrent.atomic.AtomicLong;

/**
 * One viewer's side of an MCV2 stream: which frames the viewer can decode, and how much video its connection has not
 * yet written.
 *
 * <p>A screen is encoded once for all viewers. A link starts closed and admits no frames until the channel opens
 * it after the viewer's pack and frame tracking are ready. Each opening requires a keyframe before any P frame.
 * An open link receives a keyframe or a P frame referencing the last keyframe it was sent, provided its pending video
 * bytes are within the backlog limit. Keyframes have {@link #KEYFRAME_ALLOWANCE} times that allowance. Missing a P frame
 * does not stop later P frames of the last keyframe it was sent; after missing a keyframe, a viewer waits for the next
 * decodable keyframe and keeps displaying its previous picture meanwhile.
 *
 * <p>Offers come from the thread that sends frames, one at a time; the channel opens and closes the link on the
 * main thread, and writes complete on the connection's thread. Shared state is synchronized or atomic.
 *
 * @since 1.0.0
 */
public final class Mcv2Link {

  /**
   * How many times the backlog limit a keyframe may still go out over.
   *
   * @since 1.0.0
   */
  public static final int KEYFRAME_ALLOWANCE = 2;

  private static final long NONE = -1;

  private static final String KIND_NULL_MESSAGE = "Kind must not be null!";

  private final long limit;
  private final AtomicLong backlog;

  private boolean open;
  private long lastFrame;
  private long lastKeyframe;

  private long sent;
  private long behind;
  private long undecodable;

  /**
   * Creates a closed link for a viewer that has decoded nothing yet.
   *
   * @param limit the nonnegative backlog threshold in estimated bytes before accepting another frame;
   *              zero admits a frame only when the tracked backlog is zero
   * @throws IllegalArgumentException if the limit is negative
   * @since 1.0.0
   */
  public Mcv2Link(final long limit) {
    Preconditions.checkArgument(limit >= 0, "Backlog limit must not be negative!");

    this.limit = limit;
    this.backlog = new AtomicLong();
    this.open = false;
    this.lastFrame = NONE;
    this.lastKeyframe = NONE;
  }

  synchronized void open() {
    this.open = true;
  }

  synchronized void close() {
    this.open = false;
    this.lastFrame = NONE;
    this.lastKeyframe = NONE;
  }

  /**
   * Returns whether a frame is independent or predicts from the last keyframe this viewer was sent.
   *
   * @param kind        whether the frame is a keyframe or a P frame
   * @param referenceId the id of the keyframe a P frame predicts from
   * @return true if the viewer holds what the frame needs
   * @throws NullPointerException if kind is null
   * @since 1.0.0
   */
  public synchronized boolean canDecode(final Mcv2FrameKind kind, final long referenceId) {
    Preconditions.checkNotNull(kind, KIND_NULL_MESSAGE);

    return kind == Mcv2FrameKind.KEYFRAME || (this.lastFrame != NONE && referenceId == this.lastKeyframe);
  }

  /**
   * Decides whether a frame goes to the viewer now, and when it does, records it as sent and adds its bytes to the
   * backlog; {@link #releaseBacklog(long)} takes them off again.
   *
   * <p>A closed link admits no frame, including a keyframe shared with other viewers. Each opening requires a new
   * keyframe. The threshold tests the existing backlog before adding this frame, so an accepted frame can take the
   * backlog above the threshold. Send every accepted frame and balance its byte charge with {@link #releaseBacklog(long)}.
   *
   * @param frameId     the frame's id
   * @param referenceId the id of the keyframe a P frame predicts from
   * @param kind        whether the frame is a keyframe or a P frame
   * @param bytes       the video bytes the frame puts on the viewer's connection
   * @return true if the frame is to be sent to the viewer
   * @throws NullPointerException     if kind is null
   * @throws IllegalArgumentException if frameId is outside unsigned 32-bit range or bytes is negative
   * @since 1.0.0
   */
  public synchronized boolean offer(final long frameId, final long referenceId, final Mcv2FrameKind kind, final long bytes) {
    Preconditions.checkNotNull(kind, KIND_NULL_MESSAGE);
    Preconditions.checkArgument(frameId >= 0 && frameId <= Mcv2Decoder.MAXIMUM_UNSIGNED_INT, "Frame id must be an unsigned 32-bit value!");
    Preconditions.checkArgument(bytes >= 0, "Bytes must not be negative!");

    if (!this.open) {
      return false;
    }

    final long pendingBytes = this.backlog.get();
    final long threshold = kind == Mcv2FrameKind.KEYFRAME ? allowance(this.limit) : this.limit;
    if (pendingBytes > threshold) {
      this.behind++;

      return false;
    }

    if (!this.canDecode(kind, referenceId)) {
      this.undecodable++;

      return false;
    }

    this.lastFrame = frameId;
    if (kind == Mcv2FrameKind.KEYFRAME) {
      this.lastKeyframe = frameId;
    }

    this.backlog.addAndGet(bytes);
    this.sent++;

    return true;
  }

  static long allowance(final long limit) {
    return limit > Long.MAX_VALUE / KEYFRAME_ALLOWANCE ? Long.MAX_VALUE : limit * KEYFRAME_ALLOWANCE;
  }

  /**
   * Takes a sent frame's bytes off the backlog once its write completed or failed.
   *
   * <p>Call exactly once for each charged byte, including failed writes. Partial bundle completions may split
   * a frame's charge. Nonnegative amounts and balanced accounting are caller preconditions, not checked here.
   *
   * @param bytes the bytes {@link #offer} added for the frame
   * @since 1.0.0
   */
  public void releaseBacklog(final long bytes) {
    this.backlog.addAndGet(-bytes);
  }

  synchronized boolean isOpen() {
    return this.open;
  }

  /**
   * Returns the video bytes handed to the viewer's connection and not yet written.
   *
   * @return the backlog
   * @since 1.0.0
   */
  public long getBacklog() {
    return this.backlog.get();
  }

  /**
   * Returns how many frames the viewer was sent.
   *
   * @return the frames sent
   * @since 1.0.0
   */
  public synchronized long getSent() {
    return this.sent;
  }

  /**
   * Returns how many frames the viewer missed because its connection was over the backlog limit.
   *
   * @return the frames missed for the backlog
   * @since 1.0.0
   */
  public synchronized long getBehind() {
    return this.behind;
  }

  /**
   * Returns how many frames the viewer missed because their reference was not its last sent keyframe.
   *
   * @return the frames missed for their reference
   * @since 1.0.0
   */
  public synchronized long getUndecodable() {
    return this.undecodable;
  }
}
