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
package me.brandonli.mcav.loader;

import java.nio.charset.StandardCharsets;
import org.bytedeco.ffmpeg.avutil.LogCallback;
import org.bytedeco.javacpp.BytePointer;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

final class FfmpegLogForwarder extends LogCallback {

  private static final Logger LOGGER = LoggerFactory.getLogger(FfmpegLogForwarder.class);

  /*
   * Retained because FFmpeg keeps the callback for the life of the process and JavaCPP holds it only weakly. Held here,
   * not in DependencyLoader, so the FFmpeg natives load at its first use, after the loader's platform check.
   */
  private static final FfmpegLogForwarder INSTANCE = new FfmpegLogForwarder().retainReference();

  private FfmpegLogForwarder() {}

  static FfmpegLogForwarder getInstance() {
    return INSTANCE;
  }

  @Override
  public void call(final int level, final BytePointer message) {
    final String text = message.getString(StandardCharsets.UTF_8);
    final String line = text.stripTrailing();
    LOGGER.debug("FFmpeg logged \"{}\".", line);
  }
}
