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
package me.brandonli.mcav.plugin.command.video;

import static org.mockito.Mockito.clearInvocations;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoMoreInteractions;
import static org.mockito.Mockito.when;

import me.brandonli.mcav.plugin.MCAVSandbox;
import me.brandonli.mcav.plugin.audio.AudioProvider;
import me.brandonli.mcav.plugin.locale.Message;
import me.brandonli.mcav.plugin.testing.TestServer;
import me.brandonli.mcav.plugin.utils.AudioArgument;
import me.brandonli.mcav.plugin.utils.DitheringArgument;
import me.brandonli.mcav.plugin.utils.PackCodec;
import me.brandonli.mcav.plugin.utils.PlayerArgument;
import org.bukkit.command.CommandSender;
import org.incendo.cloud.bukkit.data.MultiplePlayerSelector;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

final class VideoMcv2CommandHostingTest {

  private static final int MAP_ID = 20;

  private static final String BLOCK_DIMENSIONS = "5x3";
  private static final String INVALID_BLOCK_DIMENSIONS = "65x1";

  private static final String RESOLUTION = "640x384";

  private static final String VIDEO_FILE_NAME = "clip.mp4";

  private MCAVSandbox plugin;

  private VideoMcv2Command command;

  private MultiplePlayerSelector selector;

  private CommandSender sender;

  @BeforeEach
  void createCommand() {
    TestServer.reset();
    this.plugin = mock(MCAVSandbox.class);
    when(this.plugin.getVideoPlayerManager()).thenReturn(mock(VideoPlayerManager.class));
    when(this.plugin.getAudioProvider()).thenReturn(mock(AudioProvider.class));
    this.command = new VideoMcv2Command(this.plugin);
    clearInvocations(this.plugin);
    this.selector = mock(MultiplePlayerSelector.class);
    this.sender = mock(CommandSender.class);
  }

  @Test
  void shouldRefuseWhileTheMcv3PackIsHosted() {
    when(this.plugin.isHosting(PackCodec.MCV3)).thenReturn(true);

    this.play(BLOCK_DIMENSIONS);

    verify(this.sender).sendMessage(Message.MCV2_UNAVAILABLE.build());
    verifyNoMoreInteractions(this.sender);
    verify(this.plugin).isHosting(PackCodec.MCV3);
    verifyNoMoreInteractions(this.plugin);
  }

  @Test
  void shouldGoOnWhileTheMcv2PackIsHosted() {
    this.play(INVALID_BLOCK_DIMENSIONS);

    verify(this.sender).sendMessage(Message.UNSUPPORTED_DIMENSION.build());
    verify(this.sender, never()).sendMessage(Message.MCV2_UNAVAILABLE.build());
    verify(this.plugin).isHosting(PackCodec.MCV3);
  }

  private void play(final String blockDimensions) {
    this.command.playMcv2Video(
      this.sender,
      this.selector,
      PlayerArgument.FFMPEG,
      AudioArgument.NONE,
      RESOLUTION,
      blockDimensions,
      MAP_ID,
      Mcv2Profile.DEFAULT,
      DitheringArgument.FILTER_LITE,
      "",
      VIDEO_FILE_NAME,
      null
    );
  }
}
