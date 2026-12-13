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

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoMoreInteractions;
import static org.mockito.Mockito.when;

import me.brandonli.mcav.plugin.MCAVSandbox;
import me.brandonli.mcav.plugin.locale.Message;
import me.brandonli.mcav.plugin.testing.TestServer;
import me.brandonli.mcav.plugin.utils.PackCodec;
import org.bukkit.command.CommandSender;
import org.incendo.cloud.bukkit.data.MultiplePlayerSelector;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

final class Mcv3PlayCommandHostingTest {

  private static final String BLOCK_DIMENSIONS = "2x2";
  private static final int MAP_ID = 20;
  private static final int TICKS = 1;
  private static final int FRAMES_PER_SECOND = 30;

  private static final String STREAM_FILE_NAME = "stream.mcs";
  private static final String VIDEO_FILE_NAME = "clip.mp4";
  private static final String RESOLUTION = "640x360";

  private MCAVSandbox plugin;

  private Mcv3PlayCommand command;

  private MultiplePlayerSelector selector;

  private CommandSender sender;

  @BeforeEach
  void createCommand() {
    TestServer.reset();
    this.plugin = mock(MCAVSandbox.class);
    this.command = new Mcv3PlayCommand(this.plugin);
    this.selector = mock(MultiplePlayerSelector.class);
    this.sender = mock(CommandSender.class);
  }

  @AfterEach
  void shutDownCommand() {
    this.command.shutdown();
  }

  @Test
  void shouldRefusePlayWhileTheMcv2PackIsHosted() {
    when(this.plugin.isHosting(PackCodec.MCV2)).thenReturn(true);

    this.command.play(this.sender, this.selector, BLOCK_DIMENSIONS, MAP_ID, TICKS, STREAM_FILE_NAME);

    this.assertRefused();
  }

  @Test
  void shouldRefuseStreamWhileTheMcv2PackIsHosted() {
    when(this.plugin.isHosting(PackCodec.MCV2)).thenReturn(true);

    this.command.stream(this.sender, this.selector, BLOCK_DIMENSIONS, MAP_ID, FRAMES_PER_SECOND, STREAM_FILE_NAME);

    this.assertRefused();
  }

  @Test
  void shouldRefuseEncodeWhileTheMcv2PackIsHosted() {
    when(this.plugin.isHosting(PackCodec.MCV2)).thenReturn(true);

    this.command.encode(this.sender, VIDEO_FILE_NAME, STREAM_FILE_NAME, RESOLUTION, Mcv3Profile.DEFAULT);

    this.assertRefused();
  }

  @Test
  void shouldRefuseCancelWhileTheMcv2PackIsHosted() {
    when(this.plugin.isHosting(PackCodec.MCV2)).thenReturn(true);

    this.command.cancel(this.sender);

    this.assertRefused();
  }

  @Test
  void shouldRefuseStopWhileTheMcv2PackIsHosted() {
    when(this.plugin.isHosting(PackCodec.MCV2)).thenReturn(true);

    this.command.stop(this.sender);

    this.assertRefused();
  }

  private void assertRefused() {
    verify(this.sender).sendMessage(Message.MCV3_UNAVAILABLE.build());
    verifyNoMoreInteractions(this.sender);
    verify(this.plugin).isHosting(PackCodec.MCV2);
    verifyNoMoreInteractions(this.plugin);
  }

  @Test
  void shouldStopWhileTheMcv3PackIsHosted() {
    this.command.stop(this.sender);

    verify(this.sender).sendMessage(Message.MCV3_STOP.build());
    verify(this.plugin).isHosting(PackCodec.MCV2);
  }

  @Test
  void shouldCancelWhileTheMcv3PackIsHosted() {
    this.command.cancel(this.sender);

    verify(this.sender).sendMessage(Message.MCV3_ENCODE_NONE.build());
    verify(this.plugin).isHosting(PackCodec.MCV2);
  }
}
