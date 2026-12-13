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
package me.brandonli.mcav.bukkit.media.mcv3;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Arrays;
import org.junit.jupiter.api.Test;

final class Mcv3CompactTest {

  private static final int LARGEST_BLOCK_SIZE = 32;

  private static final int RECORD_LENGTH = 10;

  @Test
  void shouldStoreBothWholePixelVectorsInEveryTenByteRecord() {
    for (final int motionX : new int[] { -128, -7, 0, 7, 127 }) {
      for (final int motionY : new int[] { -128, -1, 0, 7, 127 }) {
        final byte[] record = { (byte) motionX, (byte) motionY, -128, 127, -1, 0, 0x18, 0x72, 0x4E, 0x5A };
        final byte[] data = Mcv3WireFrames.block(LARGEST_BLOCK_SIZE, 5, 2, record, Mcv3FrameKind.PREDICTED);
        final int offset = Mcv3Decoder.parse(data).getLeaf(0).offset();
        final byte storedX = data[offset];
        assertEquals(motionX, storedX);
        final byte storedY = data[offset + 1];
        assertEquals(motionY, storedY);
        final int recordLength = data.length - offset;
        assertEquals(RECORD_LENGTH, recordLength);
        final byte[] storedRecord = Arrays.copyOfRange(data, offset, data.length);
        assertArrayEquals(record, storedRecord);
      }
    }
  }

  @Test
  void shouldRequireExactlyTenBytesForEveryBlockSize() {
    for (final int size : new int[] { 8, 16, LARGEST_BLOCK_SIZE }) {
      for (int length = 0; length <= 20; length++) {
        this.assertRecordLengthChecked(size, length);
      }
    }
  }

  private void assertRecordLengthChecked(final int size, final int length) {
    final byte[] data = Mcv3WireFrames.block(size, 5, 0, new byte[length], Mcv3FrameKind.PREDICTED);
    if (length != RECORD_LENGTH) {
      assertThrows(Mcv3Exception.class, () -> Mcv3Decoder.parse(data));
      return;
    }

    final int payloadLength = data.length - Mcv3Decoder.parse(data).getPayloadStart();
    assertEquals(RECORD_LENGTH, payloadLength);
  }

  @Test
  void shouldRefuseEveryQuantizerAboveTwo() {
    for (int quantizer = 3; quantizer < 8; quantizer++) {
      final byte[] data = Mcv3WireFrames.block(LARGEST_BLOCK_SIZE, 5, quantizer, new byte[RECORD_LENGTH], Mcv3FrameKind.PREDICTED);
      assertThrows(Mcv3Exception.class, () -> Mcv3Decoder.parse(data));
    }
  }

  @Test
  void shouldDecodeTheWorkedCompactExampleToItsStatedPixel() {
    final int size = 16;
    final byte[] color = { 100, 120, (byte) 140 };
    final byte[] reference = new byte[size * size * Mcv3Decoder.CHANNELS];
    for (int index = 0; index < reference.length; index += Mcv3Decoder.CHANNELS) {
      System.arraycopy(color, 0, reference, index, Mcv3Decoder.CHANNELS);
    }

    final byte leftNodes = (byte) 0xFE;
    final byte rightNodes = 0x10;
    final byte[] record = { 0, 0, leftNodes, rightNodes, leftNodes, rightNodes, leftNodes, rightNodes, leftNodes, rightNodes };
    final byte[] data = Mcv3WireFrames.block(size, Mcv3Decoder.MODE_COMPACT, 2, record, Mcv3FrameKind.PREDICTED);
    final Mcv3Decoder.Frame frame = Mcv3Decoder.parse(data);
    final byte[] picture = Mcv3Decoder.decode(frame, reference, frame.getReferenceId());
    final int column = 2;
    final byte[] expected = { 93, 113, (byte) 133 };
    final byte[] top = this.pixelAt(picture, size, column, 0);
    assertArrayEquals(expected, top);

    final byte[] bottom = this.pixelAt(picture, size, column, size - 1);
    assertArrayEquals(expected, bottom);
  }

  private byte[] pixelAt(final byte[] picture, final int width, final int column, final int row) {
    final int offset = (row * width + column) * Mcv3Decoder.CHANNELS;
    return Arrays.copyOfRange(picture, offset, offset + Mcv3Decoder.CHANNELS);
  }
}
