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
package me.brandonli.mcav.plugin.locale;

/**
 * Every chat message the commands of the plugin send, each bound to its key in the message file.
 *
 * <p>Server owners change the wording and colors in {@code locale/mcav_<language>.properties} in the data folder of the
 * plugin; the keys listed here must stay. Call {@code build} on a constant, passing the values its message inserts, to
 * render it in the configured language right before sending it.
 *
 * <p>This interface only holds constants, which are immutable and thread-safe.
 *
 * @since 1.0.0
 */
public interface Message extends LocaleTools {
  /**
   * Key {@code mcav.command.hologram.disable}: confirms {@code /mcav video hologram disable}, after which videos
   * show no hologram.
   *
   * @since 1.0.0
   */
  NullComponent HOLOGRAM_DISABLED = LocaleTools.direct("mcav.command.hologram.disable");

  /**
   * Key {@code mcav.command.hologram.set}: confirms {@code /mcav video hologram set}, after which videos show their
   * title and progress in a hologram at that location.
   *
   * @since 1.0.0
   */
  NullComponent HOLOGRAM_LOCATION_SET = LocaleTools.direct("mcav.command.hologram.set");

  /**
   * Key {@code mcav.qemu.error}: {@code /mcav vm create} was run, but QEMU was not found when the plugin started and
   * MCAV cannot install it on this server.
   *
   * @since 1.0.0
   */
  NullComponent QEMU_NOT_INSTALLED = LocaleTools.direct("mcav.qemu.error");

  /**
   * Key {@code mcav.command.mcv2.pack}: sent to the viewers of an MCV2 screen right before their client is asked to
   * load the screen's resource pack.
   *
   * @since 1.0.0
   */
  NullComponent MCV2_PACK = LocaleTools.direct("mcav.command.mcv2.pack");

  /**
   * Key {@code mcav.command.mcv2.refused}: a viewer's client declined the MCV2 pack or could not load it, so the
   * viewer sees the dithered maps.
   *
   * @since 1.0.0
   */
  NullComponent MCV2_REFUSED = LocaleTools.direct("mcav.command.mcv2.refused");

  /**
   * Key {@code mcav.command.mcv2.screen.error}: no item frame in a loaded chunk holds the map id given to an MCV2
   * command, whose argument is inserted.
   *
   * @since 1.0.0
   */
  UniComponent<Integer> MCV2_SCREEN_ERROR = LocaleTools.direct("mcav.command.mcv2.screen.error", null);

  /**
   * Key {@code mcav.command.mcv2.screen.duplicate}: more than one item frame in loaded chunks holds the map id given
   * to an MCV2 command, so the command cannot tell which wall to play on. The argument names the map, the number of
   * frames and the place of each, inserted at {@code <arg:0>}.
   *
   * @since 1.0.0
   */
  UniComponent<String> MCV2_SCREEN_DUPLICATE = LocaleTools.direct("mcav.command.mcv2.screen.duplicate", null);

  /**
   * Key {@code mcav.command.mcv2.screen.turned}: an item frame in loaded chunks that holds another map of the screen
   * given to an MCV2 command faces another way than the frame of its top-left map, so MCV2 would draw the picture beside
   * the wall. The argument names the top-left map, its place and facing, and the place of each frame that faces another
   * way, inserted at {@code <arg:0>}.
   *
   * @since 1.0.0
   */
  UniComponent<String> MCV2_SCREEN_TURNED = LocaleTools.direct("mcav.command.mcv2.screen.turned", null);

  /**
   * Key {@code mcav.command.mcv2.full}: every slot of the MCV2 pack plays a screen, so the screen just started shows
   * dithered maps.
   *
   * @since 1.0.0
   */
  NullComponent MCV2_FULL = LocaleTools.direct("mcav.command.mcv2.full");

  /**
   * Key {@code mcav.command.mcv2.size.error}: the wall or the video of an MCV2 screen is larger than MCV2 plays, 63 maps
   * and 4096 pixels a side; a command that can shows dithered maps instead.
   *
   * @since 1.0.0
   */
  NullComponent MCV2_SIZE_ERROR = LocaleTools.direct("mcav.command.mcv2.size.error");

  /**
   * Key {@code mcav.command.codec.error}: the {@code --codec} at the end of the options of {@code /mcav vm create} names
   * no codec.
   *
   * @since 1.0.0
   */
  NullComponent UNKNOWN_CODEC = LocaleTools.direct("mcav.command.codec.error");

  /**
   * Key {@code mcav.command.mcv2.file.error}: the file given to {@code /mcav mcv2 play} or {@code /mcav mcv2 stream} is
   * not an MCV2 stream; the reason is inserted.
   *
   * @since 1.0.0
   */
  UniComponent<String> MCV2_FILE_ERROR = LocaleTools.direct("mcav.command.mcv2.file.error", null);

  /**
   * Key {@code mcav.command.mcv2.frame.error}: a frame of the stream given to {@code /mcav mcv2 play} or
   * {@code /mcav mcv2 stream} needs more map pages than the screen holds for its kind, so the stream is not played;
   * the reason is inserted.
   *
   * @since 1.0.0
   */
  UniComponent<String> MCV2_FRAME_ERROR = LocaleTools.direct("mcav.command.mcv2.frame.error", null);

  /**
   * Key {@code mcav.command.mcv2.pacing}: an MCV2 screen stepped down or back up the frame rates its encoder budget
   * sustains; what it chose and why is inserted.
   *
   * @since 1.0.0
   */
  UniComponent<String> MCV2_PACING = LocaleTools.direct("mcav.command.mcv2.pacing", null);

  /**
   * Key {@code mcav.command.mcv2.encode.start}: {@code /mcav mcv2 encode} started; what it encodes, how and on how many
   * threads is inserted.
   *
   * @since 1.0.0
   */
  UniComponent<String> MCV2_ENCODE_START = LocaleTools.direct("mcav.command.mcv2.encode.start", null);

  /**
   * Key {@code mcav.command.mcv2.encode.progress}: how far a file encode got; the frames and the time per frame are
   * inserted.
   *
   * @since 1.0.0
   */
  UniComponent<String> MCV2_ENCODE_PROGRESS = LocaleTools.direct("mcav.command.mcv2.encode.progress", null);

  /**
   * Key {@code mcav.command.mcv2.encode.done}: a file encode finished; what it made and how long it took is inserted.
   *
   * @since 1.0.0
   */
  UniComponent<String> MCV2_ENCODE_DONE = LocaleTools.direct("mcav.command.mcv2.encode.done", null);

  /**
   * Key {@code mcav.command.mcv2.encode.error}: a file encode failed; the reason is inserted.
   *
   * @since 1.0.0
   */
  UniComponent<String> MCV2_ENCODE_ERROR = LocaleTools.direct("mcav.command.mcv2.encode.error", null);

  /**
   * Key {@code mcav.command.mcv2.encode.busy}: {@code /mcav mcv2 encode} was run while another encode runs.
   *
   * @since 1.0.0
   */
  NullComponent MCV2_ENCODE_BUSY = LocaleTools.direct("mcav.command.mcv2.encode.busy");

  /**
   * Key {@code mcav.command.mcv2.encode.cancelled}: a file encode stopped before it finished.
   *
   * @since 1.0.0
   */
  NullComponent MCV2_ENCODE_CANCELLED = LocaleTools.direct("mcav.command.mcv2.encode.cancelled");

  /**
   * Key {@code mcav.command.mcv2.encode.none}: {@code /mcav mcv2 cancel} found no encode running.
   *
   * @since 1.0.0
   */
  NullComponent MCV2_ENCODE_NONE = LocaleTools.direct("mcav.command.mcv2.encode.none");

  /**
   * Key {@code mcav.command.mcv2.play}: confirms that {@code /mcav mcv2 play} or {@code /mcav mcv2 stream} started the
   * stream.
   *
   * @since 1.0.0
   */
  NullComponent MCV2_PLAY = LocaleTools.direct("mcav.command.mcv2.play");

  /**
   * Key {@code mcav.command.mcv2.stop}: confirms that {@code /mcav mcv2 stop} stopped the stream.
   *
   * @since 1.0.0
   */
  NullComponent MCV2_STOP = LocaleTools.direct("mcav.command.mcv2.stop");

  /**
   * Key {@code mcav.command.mcv2.unavailable}: an {@code /mcav mcv2} command was run while the server hosts the MCV3
   * pack, so it is refused; {@code mcv2.pack.codec} in {@code config.yml}, and a restart, change which pack that is.
   *
   * @since 1.0.0
   */
  NullComponent MCV2_UNAVAILABLE = LocaleTools.direct("mcav.command.mcv2.unavailable");

  /**
   * Key {@code mcav.command.mcv3.pack}: sent to the viewers of an MCV3 screen right before their client is asked to
   * load the screen's resource pack.
   *
   * @since 1.0.0
   */
  NullComponent MCV3_PACK = LocaleTools.direct("mcav.command.mcv3.pack");

  /**
   * Key {@code mcav.command.mcv3.refused}: a viewer's client declined the MCV3 pack or could not load it, so the
   * viewer sees the dithered maps.
   *
   * @since 1.0.0
   */
  NullComponent MCV3_REFUSED = LocaleTools.direct("mcav.command.mcv3.refused");

  /**
   * Key {@code mcav.command.mcv3.screen.error}: no item frame in a loaded chunk holds the map id given to an MCV3
   * command, whose argument is inserted.
   *
   * @since 1.0.0
   */
  UniComponent<Integer> MCV3_SCREEN_ERROR = LocaleTools.direct("mcav.command.mcv3.screen.error", null);

  /**
   * Key {@code mcav.command.mcv3.screen.duplicate}: more than one item frame in loaded chunks holds the map id given
   * to an MCV3 command, so the command cannot tell which wall to play on. The argument names the map, the number of
   * frames and the place of each, inserted at {@code <arg:0>}.
   *
   * @since 1.0.0
   */
  UniComponent<String> MCV3_SCREEN_DUPLICATE = LocaleTools.direct("mcav.command.mcv3.screen.duplicate", null);

  /**
   * Key {@code mcav.command.mcv3.screen.turned}: an item frame in loaded chunks that holds another map of the screen
   * given to an MCV3 command faces another way than the frame of its top-left map, so MCV3 would draw the picture beside
   * the wall. The argument names the top-left map, its place and facing, and the place of each frame that faces another
   * way, inserted at {@code <arg:0>}.
   *
   * @since 1.0.0
   */
  UniComponent<String> MCV3_SCREEN_TURNED = LocaleTools.direct("mcav.command.mcv3.screen.turned", null);

  /**
   * Key {@code mcav.command.mcv3.full}: every slot of the MCV3 pack plays a screen, so the screen just started shows
   * dithered maps.
   *
   * @since 1.0.0
   */
  NullComponent MCV3_FULL = LocaleTools.direct("mcav.command.mcv3.full");

  /**
   * Key {@code mcav.command.mcv3.size.error}: the wall or the video of an MCV3 screen is larger than MCV3 plays, 63 maps
   * and 4096 pixels a side; a command that can shows dithered maps instead.
   *
   * @since 1.0.0
   */
  NullComponent MCV3_SIZE_ERROR = LocaleTools.direct("mcav.command.mcv3.size.error");

  /**
   * Key {@code mcav.command.mcv3.file.error}: the file given to {@code /mcav mcv3 play} or {@code /mcav mcv3 stream} is
   * not an MCV3 stream; the reason is inserted.
   *
   * @since 1.0.0
   */
  UniComponent<String> MCV3_FILE_ERROR = LocaleTools.direct("mcav.command.mcv3.file.error", null);

  /**
   * Key {@code mcav.command.mcv3.frame.error}: a frame of the stream given to {@code /mcav mcv3 play} or
   * {@code /mcav mcv3 stream} needs more map pages than the screen holds for its kind, so the stream is not played;
   * the reason is inserted.
   *
   * @since 1.0.0
   */
  UniComponent<String> MCV3_FRAME_ERROR = LocaleTools.direct("mcav.command.mcv3.frame.error", null);

  /**
   * Key {@code mcav.command.mcv3.pacing}: an MCV3 screen stepped down or back up the frame rates its encoder budget
   * sustains; what it chose and why is inserted.
   *
   * @since 1.0.0
   */
  UniComponent<String> MCV3_PACING = LocaleTools.direct("mcav.command.mcv3.pacing", null);

  /**
   * Key {@code mcav.command.mcv3.encode.start}: {@code /mcav mcv3 encode} started; what it encodes, how and on how many
   * threads is inserted.
   *
   * @since 1.0.0
   */
  UniComponent<String> MCV3_ENCODE_START = LocaleTools.direct("mcav.command.mcv3.encode.start", null);

  /**
   * Key {@code mcav.command.mcv3.encode.progress}: how far a file encode got; the frames and the time per frame are
   * inserted.
   *
   * @since 1.0.0
   */
  UniComponent<String> MCV3_ENCODE_PROGRESS = LocaleTools.direct("mcav.command.mcv3.encode.progress", null);

  /**
   * Key {@code mcav.command.mcv3.encode.done}: a file encode finished; what it made and how long it took is inserted.
   *
   * @since 1.0.0
   */
  UniComponent<String> MCV3_ENCODE_DONE = LocaleTools.direct("mcav.command.mcv3.encode.done", null);

  /**
   * Key {@code mcav.command.mcv3.encode.error}: a file encode failed; the reason is inserted.
   *
   * @since 1.0.0
   */
  UniComponent<String> MCV3_ENCODE_ERROR = LocaleTools.direct("mcav.command.mcv3.encode.error", null);

  /**
   * Key {@code mcav.command.mcv3.encode.busy}: {@code /mcav mcv3 encode} was run while another encode runs.
   *
   * @since 1.0.0
   */
  NullComponent MCV3_ENCODE_BUSY = LocaleTools.direct("mcav.command.mcv3.encode.busy");

  /**
   * Key {@code mcav.command.mcv3.encode.cancelled}: a file encode stopped before it finished.
   *
   * @since 1.0.0
   */
  NullComponent MCV3_ENCODE_CANCELLED = LocaleTools.direct("mcav.command.mcv3.encode.cancelled");

  /**
   * Key {@code mcav.command.mcv3.encode.none}: {@code /mcav mcv3 cancel} found no encode running.
   *
   * @since 1.0.0
   */
  NullComponent MCV3_ENCODE_NONE = LocaleTools.direct("mcav.command.mcv3.encode.none");

  /**
   * Key {@code mcav.command.mcv3.play}: confirms that {@code /mcav mcv3 play} or {@code /mcav mcv3 stream} started the
   * stream.
   *
   * @since 1.0.0
   */
  NullComponent MCV3_PLAY = LocaleTools.direct("mcav.command.mcv3.play");

  /**
   * Key {@code mcav.command.mcv3.stop}: confirms that {@code /mcav mcv3 stop} stopped the stream.
   *
   * @since 1.0.0
   */
  NullComponent MCV3_STOP = LocaleTools.direct("mcav.command.mcv3.stop");

  /**
   * Key {@code mcav.command.mcv3.unavailable}: an {@code /mcav mcv3} command was run while the server hosts the MCV2
   * pack, so it is refused; {@code mcv2.pack.codec} in {@code config.yml}, and a restart, change which pack that is.
   *
   * @since 1.0.0
   */
  NullComponent MCV3_UNAVAILABLE = LocaleTools.direct("mcav.command.mcv3.unavailable");

  /**
   * Key {@code mcav.command.screen.build}: confirms that {@code /mcav screen} built a wall of maps.
   *
   * @since 1.0.0
   */
  NullComponent SCREEN_BUILD = LocaleTools.direct("mcav.command.screen.build");

  /**
   * Key {@code mcav.command.image.release}: {@code /mcav image release} has removed the image.
   *
   * @since 1.0.0
   */
  NullComponent RELEASE_IMAGE = LocaleTools.direct("mcav.command.image.release");

  /**
   * Key {@code mcav.command.image.release.start}: sent as soon as {@code /mcav image release} is run, before the
   * image is removed.
   *
   * @since 1.0.0
   */
  NullComponent RELEASE_IMAGE_START = LocaleTools.direct("mcav.command.image.release.start");

  /**
   * Key {@code mcav.command.image.release.error}: {@code /mcav image release} could not remove the image; the console
   * has the error.
   *
   * @since 1.0.0
   */
  NullComponent RELEASE_IMAGE_ERROR = LocaleTools.direct("mcav.command.image.release.error");

  /**
   * Key {@code mcav.command.image.load}: an {@code /mcav image} command has finished loading and now shows the image.
   *
   * @since 1.0.0
   */
  NullComponent LOAD_IMAGE = LocaleTools.direct("mcav.command.image.load");

  /**
   * Key {@code mcav.command.image.load.start}: an {@code /mcav image} command accepted its arguments and started
   * loading the image in the background.
   *
   * @since 1.0.0
   */
  NullComponent LOAD_IMAGE_START = LocaleTools.direct("mcav.command.image.load.start");

  /**
   * Key {@code mcav.command.image.unavailable}: an {@code /mcav image} command could not show the image it was given,
   * for example a missing file, a file that is not an image, or a URL that does not answer. The argument is why,
   * naming the image, inserted at {@code <arg:0>}.
   *
   * @since 1.0.0
   */
  UniComponent<String> IMAGE_UNAVAILABLE = LocaleTools.direct("mcav.command.image.unavailable", null);

  /**
   * Key {@code mcav.command.vm.path.error}: the virtual machine could not start because the QEMU program for the
   * chosen architecture, such as {@code qemu-system-x86_64}, is not on the {@code PATH} of the server.
   *
   * @since 1.0.0
   */
  NullComponent VM_PATH = LocaleTools.direct("mcav.command.vm.path.error");

  /**
   * Key {@code mcav.command.interaction.remove}: {@code /mcav browser interact}, {@code /mcav vm interact} or
   * {@code /mcav vnc interact} switched chat input off, so the chat messages of the player go to chat again.
   *
   * @since 1.0.0
   */
  NullComponent INTERACT_DISABLE = LocaleTools.direct("mcav.command.interaction.remove");

  /**
   * Key {@code mcav.command.interaction.add}: {@code /mcav browser interact}, {@code /mcav vm interact} or
   * {@code /mcav vnc interact} switched chat input on, so the chat messages of the player are typed into the screen.
   *
   * @since 1.0.0
   */
  NullComponent INTERACT_ENABLE = LocaleTools.direct("mcav.command.interaction.add");

  /**
   * Key {@code mcav.command.vm.loading}: {@code /mcav vm create} accepted its arguments and is starting the virtual
   * machine in the background.
   *
   * @since 1.0.0
   */
  NullComponent VM_LOADING = LocaleTools.direct("mcav.command.vm.loading");

  /**
   * Key {@code mcav.command.vm.audio.unsupported}: {@code /mcav vm create} chose an audio output for an architecture
   * whose machines get no sound card.
   *
   * @since 1.0.0
   */
  NullComponent VM_NO_SOUND = LocaleTools.direct("mcav.command.vm.audio.unsupported");

  /**
   * Key {@code mcav.command.vm.create}: the virtual machine started and now shows on the maps.
   *
   * @since 1.0.0
   */
  NullComponent VM_CREATE = LocaleTools.direct("mcav.command.vm.create");

  /**
   * Key {@code mcav.command.vm.release}: {@code /mcav vm release} stopped the virtual machine.
   *
   * @since 1.0.0
   */
  NullComponent VM_RELEASE = LocaleTools.direct("mcav.command.vm.release");

  /**
   * Key {@code mcav.command.vm.release.error}: {@code /mcav vm release} could not stop the virtual machine;
   * the console has the error.
   *
   * @since 1.0.0
   */
  NullComponent VM_RELEASE_ERROR = LocaleTools.direct("mcav.command.vm.release.error");

  /**
   * Key {@code mcav.command.vnc.loading}: {@code /mcav vnc create} accepted its arguments and connects to the VNC
   * server in the background.
   *
   * @since 1.0.0
   */
  NullComponent VNC_LOADING = LocaleTools.direct("mcav.command.vnc.loading");

  /**
   * Key {@code mcav.command.vnc.create}: the desktop of {@code /mcav vnc create} now shows on the maps.
   *
   * @since 1.0.0
   */
  NullComponent VNC_CREATE = LocaleTools.direct("mcav.command.vnc.create");

  /**
   * Key {@code mcav.command.vnc.release}: {@code /mcav vnc release} disconnected from the desktop.
   *
   * @since 1.0.0
   */
  NullComponent VNC_RELEASE = LocaleTools.direct("mcav.command.vnc.release");

  /**
   * Key {@code mcav.command.vnc.release.error}: {@code /mcav vnc release} could not disconnect from the
   * desktop; the console has the error.
   *
   * @since 1.0.0
   */
  NullComponent VNC_RELEASE_ERROR = LocaleTools.direct("mcav.command.vnc.release.error");

  /**
   * Key {@code mcav.command.vnc.error}: {@code /mcav vnc create} could not connect to the VNC server, or it refused
   * the password; the console has the error.
   *
   * @since 1.0.0
   */
  NullComponent VNC_ERROR = LocaleTools.direct("mcav.command.vnc.error");

  /**
   * Key {@code mcav.command.vnc.server.error}: the server named in {@code /mcav vnc create}, the argument, is not a
   * {@code host:port} listed in {@code vnc.allowed-hosts} of {@code config.yml}.
   *
   * @since 1.0.0
   */
  UniComponent<String> VNC_NOT_ALLOWED = LocaleTools.direct("mcav.command.vnc.server.error", null);

  /**
   * Key {@code mcav.command.audio.http}: sent to every viewer of a video played with the {@code HTTP_SERVER} audio
   * output. The argument is the address of the audio web page, inserted at {@code $URL$}.
   *
   * @since 1.0.0
   */
  UniComponent<String> AUDIO_HTTP = LocaleTools.direct("mcav.command.audio.http", null);

  /**
   * Key {@code mcav.command.audio.discord}: sent to every viewer of a video played with the {@code DISCORD_BOT} audio
   * output. The argument is the link to the voice channel, inserted at {@code $URL$}.
   *
   * @since 1.0.0
   */
  UniComponent<String> AUDIO_DISCORD = LocaleTools.direct("mcav.command.audio.discord", null);

  /**
   * Key {@code mcav.command.video.resume}: confirms {@code /mcav video resume}.
   *
   * @since 1.0.0
   */
  NullComponent RESUME_PLAYER = LocaleTools.direct("mcav.command.video.resume");

  /**
   * Key {@code mcav.command.video.resume.failed}: {@code /mcav video resume} was run, but the video player could not
   * be resumed because playback has already ended; the start command plays it again.
   *
   * @since 1.0.0
   */
  NullComponent RESUME_PLAYER_FAILED = LocaleTools.direct("mcav.command.video.resume.failed");

  /**
   * Key {@code mcav.command.player.unsupported}: a video command chose the {@code VLC} player, but VLC is not
   * installed on the server.
   *
   * @since 1.0.0
   */
  NullComponent UNSUPPORTED_PLAYER = LocaleTools.direct("mcav.command.player.unsupported");

  /**
   * Key {@code mcav.command.player.preparing}: a video command chose the {@code VLC} player while the library is still
   * preparing VLC in the background, which takes a few minutes on the first start of a server without VLC.
   *
   * @since 1.0.0
   */
  NullComponent VLC_PREPARING = LocaleTools.direct("mcav.command.player.preparing");

  /**
   * Key {@code mcav.command.ytdlp.preparing}: a video command was given a web page, such as a YouTube video, while the
   * library is still preparing yt-dlp in the background, which resolves such pages.
   *
   * @since 1.0.0
   */
  NullComponent YTDLP_PREPARING = LocaleTools.direct("mcav.command.ytdlp.preparing");

  /**
   * Key {@code mcav.command.video.release.start}: sent as soon as {@code /mcav video release} is run, before the video
   * is stopped.
   *
   * @since 1.0.0
   */
  NullComponent RELEASE_PLAYER_START = LocaleTools.direct("mcav.command.video.release.start");

  /**
   * Key {@code mcav.command.video.load.error}: a video command was run while another video is still starting; only
   * one video can start at a time.
   *
   * @since 1.0.0
   */
  NullComponent PLAYER_ERROR = LocaleTools.direct("mcav.command.video.load.error");

  /**
   * Key {@code mcav.command.video.release}: {@code /mcav video release} has stopped the video.
   *
   * @since 1.0.0
   */
  NullComponent RELEASE_PLAYER = LocaleTools.direct("mcav.command.video.release");

  /**
   * Key {@code mcav.command.video.release.error}: {@code /mcav video release} could not stop the video; the console has
   * the error.
   *
   * @since 1.0.0
   */
  NullComponent RELEASE_PLAYER_ERROR = LocaleTools.direct("mcav.command.video.release.error");

  /**
   * Key {@code mcav.command.video.pause}: confirms {@code /mcav video pause}.
   *
   * @since 1.0.0
   */
  NullComponent PAUSE_PLAYER = LocaleTools.direct("mcav.command.video.pause");

  /**
   * Key {@code mcav.command.video.seek}: {@code /mcav video seek} jumped to the time inserted, from the start of the
   * video.
   *
   * @since 1.0.0
   */
  UniComponent<String> SEEK_PLAYER = LocaleTools.direct("mcav.command.video.seek", null);

  /**
   * Key {@code mcav.command.video.seek.invalid}: the position given to {@code /mcav video seek}, which is inserted, is
   * not a time.
   *
   * @since 1.0.0
   */
  UniComponent<String> SEEK_INVALID = LocaleTools.direct("mcav.command.video.seek.invalid", null);

  /**
   * Key {@code mcav.command.video.seek.failed}: {@code /mcav video seek} could not jump, because nothing plays or the
   * video is a live stream or a camera.
   *
   * @since 1.0.0
   */
  NullComponent SEEK_FAILED = LocaleTools.direct("mcav.command.video.seek.failed");

  /**
   * Key {@code mcav.command.video.seek.relative}: the VLC player does not tell its position, so it only jumps to a time
   * from the start.
   *
   * @since 1.0.0
   */
  NullComponent SEEK_RELATIVE_UNSUPPORTED = LocaleTools.direct("mcav.command.video.seek.relative");

  /**
   * Key {@code mcav.command.video.volume}: {@code /mcav video volume} set the volume in percent, which is inserted.
   *
   * @since 1.0.0
   */
  UniComponent<Integer> VOLUME_SET = LocaleTools.direct("mcav.command.video.volume", null);

  /**
   * Key {@code mcav.command.video.speed}: {@code /mcav video speed} set the speed, which is inserted.
   *
   * @since 1.0.0
   */
  UniComponent<String> SPEED_SET = LocaleTools.direct("mcav.command.video.speed", null);

  /**
   * Key {@code mcav.command.video.speed.failed}: {@code /mcav video speed} could not change the speed, because
   * nothing plays or the video is a live stream or a camera.
   *
   * @since 1.0.0
   */
  NullComponent SPEED_FAILED = LocaleTools.direct("mcav.command.video.speed.failed");

  /**
   * Key {@code mcav.command.video.vlc}: the VLC player neither changes speed nor loops.
   *
   * @since 1.0.0
   */
  NullComponent VLC_UNSUPPORTED = LocaleTools.direct("mcav.command.video.vlc");

  /**
   * Key {@code mcav.command.video.loop.on}: {@code /mcav video loop true} made videos play again when they end.
   *
   * @since 1.0.0
   */
  NullComponent LOOP_ON = LocaleTools.direct("mcav.command.video.loop.on");

  /**
   * Key {@code mcav.command.video.loop.off}: {@code /mcav video loop false} made videos stop at their end.
   *
   * @since 1.0.0
   */
  NullComponent LOOP_OFF = LocaleTools.direct("mcav.command.video.loop.off");

  /**
   * Key {@code mcav.command.video.devices}: {@code /mcav video devices} lists the capture devices, inserted as their
   * numbers and names.
   *
   * @since 1.0.0
   */
  UniComponent<String> DEVICE_LIST = LocaleTools.direct("mcav.command.video.devices", null);

  /**
   * Key {@code mcav.command.video.devices.none}: the server has no capture device.
   *
   * @since 1.0.0
   */
  NullComponent DEVICE_NONE = LocaleTools.direct("mcav.command.video.devices.none");

  /**
   * Key {@code mcav.command.video.device.permission}: playing a capture device, or a raw FFmpeg input, needs its own
   * permission.
   *
   * @since 1.0.0
   */
  NullComponent DEVICE_PERMISSION = LocaleTools.direct("mcav.command.video.device.permission");

  /**
   * Key {@code mcav.command.video.device.unlisted}: the device number given to the {@code DEVICE} player, which is
   * inserted, was not listed by {@code /mcav video devices}.
   *
   * @since 1.0.0
   */
  UniComponent<String> DEVICE_UNLISTED = LocaleTools.direct("mcav.command.video.device.unlisted", null);

  /**
   * Key {@code mcav.command.filters.invalid}: the {@code --filters} option of a video or image command cannot be used,
   * for the reason inserted.
   *
   * @since 1.0.0
   */
  UniComponent<String> FILTERS_INVALID = LocaleTools.direct("mcav.command.filters.invalid", null);

  /**
   * Key {@code mcav.command.video.start}: tells the sender of a video command that the video is playing.
   *
   * @since 1.0.0
   */
  NullComponent START_VIDEO = LocaleTools.direct("mcav.command.video.start");

  /**
   * Key {@code mcav.command.video.info}: sent to every viewer while a video command resolves the media, which can
   * take a few seconds for websites that go through yt-dlp.
   *
   * @since 1.0.0
   */
  NullComponent LOAD_VIDEO = LocaleTools.direct("mcav.command.video.info");

  /**
   * Key {@code mcav.command.browser.release}: {@code /mcav browser release} closed the browser.
   *
   * @since 1.0.0
   */
  NullComponent RELEASE_BROWSER = LocaleTools.direct("mcav.command.browser.release");

  /**
   * Key {@code mcav.command.browser.release.error}: {@code /mcav browser release} could not close the
   * browser; the console has the error.
   *
   * @since 1.0.0
   */
  NullComponent RELEASE_BROWSER_ERROR = LocaleTools.direct("mcav.command.browser.release.error");

  /**
   * Key {@code mcav.command.browser.start}: the browser of {@code /mcav browser create} started and now shows on the
   * maps.
   *
   * @since 1.0.0
   */
  NullComponent START_BROWSER = LocaleTools.direct("mcav.command.browser.start");

  /**
   * Key {@code mcav.command.mrl.error}: a video or image command got an empty source, or an image command got an animated
   * GIF, a capture device or an FFmpeg input, or could not load the image for a reason that the console logs.
   *
   * @since 1.0.0
   */
  NullComponent UNSUPPORTED_MRL = LocaleTools.direct("mcav.command.mrl.error");

  /**
   * Key {@code mcav.command.url.error}: the address given to {@code /mcav browser create} is not an {@code http} or
   * {@code https} URL.
   *
   * @since 1.0.0
   */
  NullComponent UNSUPPORTED_URL = LocaleTools.direct("mcav.command.url.error");

  /**
   * Key {@code mcav.command.dimension.error}: a resolution or size argument is not written as
   * {@code <width>x<height>} with positive whole numbers.
   *
   * @since 1.0.0
   */
  NullComponent UNSUPPORTED_DIMENSION = LocaleTools.direct("mcav.command.dimension.error");

  /**
   * Key {@code mcav.command.map.error}: the map ids of {@code /mcav screen} lie too far past the maps the world
   * already has, or one of them belonged to a map that no longer exists.
   *
   * @since 1.0.0
   */
  NullComponent UNSUPPORTED_MAP_ID = LocaleTools.direct("mcav.command.map.error");

  /**
   * Key {@code mcav.command.flags.error}: the {@code --yt-dlp} options of a video command name an option the commands
   * do not accept. The argument is why they were refused, inserted at {@code <arg:0>}.
   *
   * @since 1.0.0
   */
  UniComponent<String> UNSUPPORTED_FLAGS = LocaleTools.direct("mcav.command.flags.error", null);

  /**
   * Key {@code mcav.command.vm.flags.error}: the QEMU options of {@code /mcav vm create} name an option the command
   * does not accept, or a disk image outside the image folder of the plugin. The argument is why they were refused,
   * inserted at {@code <arg:0>}.
   *
   * @since 1.0.0
   */
  UniComponent<String> UNSUPPORTED_VM_FLAGS = LocaleTools.direct("mcav.command.vm.flags.error", null);

  /**
   * Key {@code mcav.command.dump.result}: {@code /mcav dump} uploaded the diagnostic dump. The argument is its link,
   * inserted at {@code $URL$}, to share when asking for support.
   *
   * @since 1.0.0
   */
  UniComponent<String> SEND_DUMP = LocaleTools.direct("mcav.command.dump.result", null);

  /**
   * Key {@code mcav.command.dump.load}: sent as soon as {@code /mcav dump} starts collecting and uploading the dump.
   *
   * @since 1.0.0
   */
  NullComponent CREATE_DUMP = LocaleTools.direct("mcav.command.dump.load");

  /**
   * Key {@code mcav.command.dump.error}: the dump of {@code /mcav dump} could not be uploaded; the console has the
   * error.
   *
   * @since 1.0.0
   */
  NullComponent DUMP_FAILED = LocaleTools.direct("mcav.command.dump.error");

  /**
   * Key {@code mcav.command.browser.error}: the browser of {@code /mcav browser create} failed to start, for example
   * because the page could not be loaded; the console has the error.
   *
   * @since 1.0.0
   */
  NullComponent BROWSER_ERROR = LocaleTools.direct("mcav.command.browser.error");

  /**
   * Key {@code mcav.command.browser.loading}: {@code /mcav browser create} accepted its arguments and is starting the
   * browser in the background, which downloads it first on its first start on the server.
   *
   * @since 1.0.0
   */
  NullComponent BROWSER_LOADING = LocaleTools.direct("mcav.command.browser.loading");

  /**
   * Key {@code mcav.command.browser.unsupported}: {@code /mcav browser create} was run on a server whose operating
   * system or processor the browser does not run on.
   *
   * @since 1.0.0
   */
  NullComponent BROWSER_UNSUPPORTED = LocaleTools.direct("mcav.command.browser.unsupported");

  /**
   * Key {@code mcav.command.browser.unavailable}: the browser cannot run on this server, because its download or the
   * check of the download failed, or the server lacks a library it needs; the console has the details.
   *
   * @since 1.0.0
   */
  NullComponent BROWSER_UNAVAILABLE = LocaleTools.direct("mcav.command.browser.unavailable");

  /**
   * Key {@code mcav.command.browser.refused}: the browser refused the page, because its address is not public and the
   * browser on this server opens only public addresses.
   *
   * @since 1.0.0
   */
  NullComponent BROWSER_REFUSED = LocaleTools.direct("mcav.command.browser.refused");

  /**
   * Key {@code mcav.command.video.start.error}: a video command failed while starting the video; the console has the
   * error.
   *
   * @since 1.0.0
   */
  NullComponent VIDEO_START_ERROR = LocaleTools.direct("mcav.command.video.start.error");

  /**
   * Key {@code mcav.command.video.playback.error}: a video failed after playback started; the console has the error
   * and its stack trace.
   *
   * @since 1.0.0
   */
  NullComponent VIDEO_PLAYBACK_ERROR = LocaleTools.direct("mcav.command.video.playback.error");

  /**
   * Key {@code mcav.command.video.stream.refused}: a video command refused a stream that yt-dlp reported for a web
   * page, because its scheme is not {@code http} or {@code https}. The argument is why, naming the page and the
   * scheme, inserted at {@code <arg:0>}.
   *
   * @since 1.0.0
   */
  UniComponent<String> VIDEO_STREAM_REFUSED = LocaleTools.direct("mcav.command.video.stream.refused", null);

  /**
   * Key {@code mcav.command.video.unavailable}: a video command could not play the video it was given, because it is
   * not a file, a URL, a device index or an FFmpeg input, the player could not open it, or yt-dlp could not resolve
   * the page. The argument is why, naming the video, inserted at {@code <arg:0>}.
   *
   * @since 1.0.0
   */
  UniComponent<String> VIDEO_UNAVAILABLE = LocaleTools.direct("mcav.command.video.unavailable", null);

  /**
   * Key {@code mcav.command.vm.error}: the virtual machine of {@code /mcav vm create} failed to start for a reason
   * other than a missing QEMU program; the console has the error.
   *
   * @since 1.0.0
   */
  NullComponent VM_ERROR = LocaleTools.direct("mcav.command.vm.error");

  /**
   * Key {@code mcav.command.audio.not_ready}: a video command chose the Discord bot, the HTTP server or Simple Voice
   * Chat as the audio output, which is enabled but still starting or failed to start.
   *
   * @since 1.0.0
   */
  NullComponent AUDIO_NOT_READY = LocaleTools.direct("mcav.command.audio.not_ready");

  /**
   * Key {@code mcav.command.audio.simple_voice_chat.off}: a command chose Simple Voice Chat as the audio output while
   * {@code simple-voice-chat.enabled} is {@code false} in {@code config.yml}, so MCAV never registered with Simple
   * Voice Chat, which may not be installed either.
   *
   * @since 1.0.0
   */
  NullComponent SIMPLE_VOICE_CHAT_OFF = LocaleTools.direct("mcav.command.audio.simple_voice_chat.off");

  /**
   * Key {@code mcav.command.audio.discord_bot.off}: a command chose the Discord bot as the audio output while
   * {@code discord-bot.enabled} is {@code false} in {@code config.yml}.
   *
   * @since 1.0.0
   */
  NullComponent DISCORD_BOT_OFF = LocaleTools.direct("mcav.command.audio.discord_bot.off");

  /**
   * Key {@code mcav.command.audio.http_server.off}: a command chose the audio web page as the audio output while
   * {@code http-server.enabled} is {@code false} in {@code config.yml}.
   *
   * @since 1.0.0
   */
  NullComponent HTTP_SERVER_OFF = LocaleTools.direct("mcav.command.audio.http_server.off");

  /**
   * Key {@code mcav.command.scoreboard.lines.error}: a scoreboard video or image asked for more lines than the
   * sidebar can show.
   *
   * @since 1.0.0
   */
  NullComponent SCOREBOARD_LINES = LocaleTools.direct("mcav.command.scoreboard.lines.error");
}
