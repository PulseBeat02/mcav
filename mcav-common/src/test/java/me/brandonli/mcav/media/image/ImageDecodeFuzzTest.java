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
package me.brandonli.mcav.media.image;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.code_intelligence.jazzer.junit.FuzzTest;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import me.brandonli.mcav.media.source.file.FileSource;
import org.bytedeco.opencv.global.opencv_core;
import org.bytedeco.opencv.opencv_core.Mat;
import org.junit.jupiter.api.Tag;

// Fuzzes image decoding: any bytes become an image of a positive size or are refused with the documented IllegalArgumentException.
@Tag("fuzz")
final class ImageDecodeFuzzTest {

  private static final String FILE_PREFIX = "image-decode-";
  private static final String FILE_SUFFIX = ".png";

  @FuzzTest(maxDuration = "30s")
  void shouldDecodeAnImageOrRefuseTheBytes(final byte[] encoded) {
    final ImageBuffer image;
    try {
      image = ImageBuffer.bytes(encoded);
    } catch (final IllegalArgumentException exception) {
      return;
    }

    try {
      final int width = image.getWidth();
      final int height = image.getHeight();
      final boolean positive = width > 0 && height > 0;
      assertTrue(positive, () -> "a decoded image of %sx%s".formatted(width, height));

      final int[] pixels = image.getPixels();
      final long expected = (long) width * height;
      assertEquals(expected, pixels.length, "one packed integer per pixel");
    } finally {
      image.release();
    }
  }

  @FuzzTest(maxDuration = "30s")
  void shouldDecodeAFileWithItsAlphaOrRefuseIt(final byte[] encoded) throws IOException {
    final Path file = Files.createTempFile(FILE_PREFIX, FILE_SUFFIX);
    try {
      Files.write(file, encoded);
      this.assertBgraOrRefuseFile(file);
    } finally {
      Files.delete(file);
    }
  }

  private void assertBgraOrRefuseFile(final Path file) {
    final Mat image;
    try {
      image = MatImageBuffer.readBgra(FileSource.path(file));
    } catch (final IllegalArgumentException exception) {
      return;
    }

    try {
      final int type = image.type();
      final int width = image.cols();
      final int height = image.rows();
      final boolean positive = width > 0 && height > 0;
      assertEquals(opencv_core.CV_8UC4, type);
      assertTrue(positive, () -> "Decoded image dimensions %sx%s must be positive!".formatted(width, height));
    } finally {
      image.release();
    }
  }
}
