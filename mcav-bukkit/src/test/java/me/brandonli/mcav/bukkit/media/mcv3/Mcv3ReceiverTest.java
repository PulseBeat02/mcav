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

import static me.brandonli.mcav.bukkit.media.mcv3.Mcv3Trees.motion;
import static me.brandonli.mcav.bukkit.media.mcv3.Mcv3Trees.solid;
import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Arrays;
import java.util.List;
import java.util.concurrent.ForkJoinPool;
import org.junit.jupiter.api.Test;

final class Mcv3ReceiverTest {

  private static final String STALE_FRAME_MESSAGE = "Stale or ambiguous frame number!";

  private byte[] keyframeWithId(final long id, final int gray) {
    return Mcv3Trees.write(4, 4, id, id, Mcv3FrameKind.KEYFRAME, List.of(solid(gray, gray, gray)));
  }

  @Test
  void shouldCommitNewerFramesOnly() {
    final Mcv3Receiver receiver = new Mcv3Receiver();
    final boolean noFrameYet = receiver.getFrameId().isEmpty();
    assertTrue(noFrameYet);

    receiver.accept(this.keyframeWithId(5, 1));
    final long acceptedFrameId = receiver.getFrameId().orElseThrow();
    assertEquals(5, acceptedFrameId);

    final Mcv3Exception exception = assertThrows(Mcv3Exception.class, () -> receiver.accept(this.keyframeWithId(5, 2)));
    final String message = exception.getMessage();
    assertEquals(STALE_FRAME_MESSAGE, message);
    assertThrows(Mcv3Exception.class, () -> receiver.accept(this.keyframeWithId(4, 2)));
    assertThrows(Mcv3Exception.class, () -> receiver.accept(this.keyframeWithId(5 + 0x80000000L, 2)));

    final long frameIdAfterRejections = receiver.getFrameId().orElseThrow();
    assertEquals(5, frameIdAfterRejections);
  }

  @Test
  void shouldRefuseNullFrameBytes() {
    final Mcv3Receiver receiver = new Mcv3Receiver();

    assertThrows(NullPointerException.class, () -> receiver.accept(null));
  }

  @Test
  void shouldStillRequireAFrameAfterFrameZeroToBeNewer() {
    final Mcv3Receiver receiver = new Mcv3Receiver();
    receiver.accept(this.keyframeWithId(0, 1));

    final Mcv3Exception exception = assertThrows(Mcv3Exception.class, () -> receiver.accept(this.keyframeWithId(0, 2)));
    final String message = exception.getMessage();
    assertEquals(STALE_FRAME_MESSAGE, message);

    final long frameId = receiver.getFrameId().orElseThrow();
    assertEquals(0, frameId);
  }

  @Test
  void shouldWrapFrameIdsAroundThirtyTwoBits() {
    final Mcv3Receiver receiver = new Mcv3Receiver();
    receiver.accept(this.keyframeWithId(0xFFFFFFFFL, 1));
    final byte[] picture = receiver.accept(this.keyframeWithId(0, 9));

    final byte[] expected = new byte[] { 9, 9, 9 };
    final byte[] firstPixel = Arrays.copyOf(picture, 3);
    assertArrayEquals(expected, firstPixel);

    final long frameId = receiver.getFrameId().orElseThrow();
    assertEquals(0, frameId);
  }

  @Test
  void shouldKeepItsStateWhenAFrameFails() {
    final Mcv3Receiver receiver = new Mcv3Receiver();
    receiver.accept(this.keyframeWithId(1, 3));
    final byte[] orphan = Mcv3Trees.write(4, 4, 2, 7, Mcv3FrameKind.PREDICTED, List.of(motion(0, 0)));
    assertThrows(Mcv3Exception.class, () -> receiver.accept(orphan));

    final long frameIdAfterOrphan = receiver.getFrameId().orElseThrow();
    assertEquals(1, frameIdAfterOrphan);

    final byte[] expected = new byte[4 * 4 * 3];
    Arrays.fill(expected, (byte) 3);
    final byte[] next = Mcv3Trees.write(4, 4, 2, 1, Mcv3FrameKind.PREDICTED, List.of(motion(0, 0)));
    final byte[] nextPicture = assertDoesNotThrow(() -> receiver.accept(next));
    assertArrayEquals(expected, nextPicture);

    final long frameIdAfterNext = receiver.getFrameId().orElseThrow();
    assertEquals(2, frameIdAfterNext);

    final byte[] anotherOrphan = Mcv3Trees.write(4, 4, 3, 8, Mcv3FrameKind.PREDICTED, List.of(motion(0, 0)));
    assertThrows(Mcv3Exception.class, () -> receiver.accept(anotherOrphan));

    final byte[] retry = Mcv3Trees.write(4, 4, 3, 1, Mcv3FrameKind.PREDICTED, List.of(motion(0, 0)));
    final byte[] retryPicture = assertDoesNotThrow(() -> receiver.accept(retry));
    assertArrayEquals(expected, retryPicture);

    final long frameIdAfterRetry = receiver.getFrameId().orElseThrow();
    assertEquals(3, frameIdAfterRetry);
  }

  @Test
  void shouldAcceptTheHeldKeyframeAndRefuseAnOlderKeyframeAsAReference() {
    final Mcv3Receiver receiver = new Mcv3Receiver();
    receiver.accept(this.keyframeWithId(1, 3));
    final byte[] next = Mcv3Trees.write(4, 4, 2, 1, Mcv3FrameKind.PREDICTED, List.of(motion(0, 0)));
    receiver.accept(next);

    final byte[] fromHeldKeyframe = Mcv3Trees.write(4, 4, 3, 1, Mcv3FrameKind.PREDICTED, List.of(motion(0, 0)));
    final byte[] picture = assertDoesNotThrow(() -> receiver.accept(fromHeldKeyframe));
    final byte[] expected = new byte[4 * 4 * 3];
    Arrays.fill(expected, (byte) 3);
    assertArrayEquals(expected, picture);

    final long frameIdAfterPrediction = receiver.getFrameId().orElseThrow();
    assertEquals(3, frameIdAfterPrediction);

    receiver.accept(this.keyframeWithId(4, 9));
    final byte[] stale = Mcv3Trees.write(4, 4, 5, 1, Mcv3FrameKind.PREDICTED, List.of(motion(0, 0)));
    assertThrows(Mcv3Exception.class, () -> receiver.accept(stale));

    final long frameId = receiver.getFrameId().orElseThrow();
    assertEquals(4, frameId);
  }

  @Test
  void shouldDecodeAPFrameAfterSkippedPFrames() {
    try (final ForkJoinPool pool = new ForkJoinPool(1)) {
      final Mcv3 encoder = new Mcv3(Mcv3.Settings.DEFAULT.withLambda(0), pool, 1, Mcv3.Verification.VERIFIED);
      final byte[] source = new byte[4 * 4 * 3];
      final byte[] keyframe = encoder.encode(source, 4, 4, 0);
      Arrays.fill(source, (byte) 30);
      encoder.encode(source, 4, 4, 1);
      Arrays.fill(source, (byte) 60);
      encoder.encode(source, 4, 4, 2);
      Arrays.fill(source, (byte) 90);
      final byte[] predicted = encoder.encode(source, 4, 4, 3);
      final Mcv3Decoder.Frame frame = Mcv3Decoder.parse(predicted);
      final boolean keyframeKind = frame.isKeyframe();
      assertFalse(keyframeKind);

      final byte[] expected = encoder.getReference().orElseThrow();
      final Mcv3Receiver receiver = new Mcv3Receiver();
      receiver.accept(keyframe);
      final byte[] picture = assertDoesNotThrow(() -> receiver.accept(predicted));
      assertArrayEquals(expected, picture);

      final long frameId = receiver.getFrameId().orElseThrow();
      assertEquals(3, frameId);
    }
  }

  @Test
  void shouldRejectAReferenceWithTheSamePixelCountButDifferentDimensions() {
    final Mcv3Receiver receiver = new Mcv3Receiver();
    receiver.accept(Mcv3Trees.write(8, 16, 0, 0, Mcv3FrameKind.KEYFRAME, List.of(solid(1, 2, 3))));
    final byte[] wrongShape = Mcv3Trees.write(16, 8, 1, 0, Mcv3FrameKind.PREDICTED, List.of(motion(0, 0)));
    final Mcv3Exception shapeException = assertThrows(Mcv3Exception.class, () -> receiver.accept(wrongShape));
    final String shapeMessage = shapeException.getMessage();
    assertEquals("Reference frame dimensions mismatch!", shapeMessage);

    final long frameIdAfterWrongShape = receiver.getFrameId().orElseThrow();
    assertEquals(0, frameIdAfterWrongShape);

    final byte[] wrongHeight = Mcv3Trees.write(8, 8, 1, 0, Mcv3FrameKind.PREDICTED, List.of(motion(0, 0)));
    final Mcv3Exception heightException = assertThrows(Mcv3Exception.class, () -> receiver.accept(wrongHeight));
    final String heightMessage = heightException.getMessage();
    assertEquals("Reference frame dimensions mismatch!", heightMessage);

    final long frameIdAfterWrongHeight = receiver.getFrameId().orElseThrow();
    assertEquals(0, frameIdAfterWrongHeight);

    assertDoesNotThrow(() -> receiver.accept(Mcv3Trees.write(8, 16, 1, 0, Mcv3FrameKind.PREDICTED, List.of(motion(0, 0)))));
  }
}
