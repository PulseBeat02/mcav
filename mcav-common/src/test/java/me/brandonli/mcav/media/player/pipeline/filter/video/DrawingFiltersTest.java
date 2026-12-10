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
package me.brandonli.mcav.media.player.pipeline.filter.video;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.nio.ByteBuffer;
import me.brandonli.mcav.media.image.ImageBuffer;
import me.brandonli.mcav.testing.Images;
import org.bytedeco.javacpp.BytePointer;
import org.bytedeco.opencv.global.opencv_core;
import org.bytedeco.opencv.global.opencv_imgproc;
import org.bytedeco.opencv.opencv_core.Mat;
import org.bytedeco.opencv.opencv_core.Point;
import org.bytedeco.opencv.opencv_core.Scalar;
import org.junit.jupiter.api.Test;

final class DrawingFiltersTest {

  private static final double CHANNEL_MAXIMUM = 255.0;
  private static final double[] WHITE = { CHANNEL_MAXIMUM, CHANNEL_MAXIMUM, CHANNEL_MAXIMUM };
  private static final int BLACK_ARGB = 0xFF000000;
  private static final int WHITE_ARGB = 0xFFFFFFFF;
  private static final int RED_ARGB = 0xFFFF0000;
  private static final int BLUE_ARGB = 0xFF0000FF;

  private static final int SHAPE_IMAGE_SIZE = 11;

  private static final int REGION_IMAGE_WIDTH = 3;
  private static final int REGION_IMAGE_HEIGHT = 2;

  private static final int OVERLAY_SIZE = 2;
  private static final int OVERLAY_FRAME_SIZE = 4;

  private static final String CHANGE_REPORTED_MESSAGE = "the filter reports the change, which decides whether the result is written back";

  private static final String OUTLINE_ONLY_MESSAGE = "only the outline is drawn";

  private static int pixelAt(final ImageBuffer image, final int column, final int row) {
    final int[] pixels = image.getPixels();
    final int width = image.getWidth();
    return pixels[row * width + column];
  }

  private static int countNonBlack(final ImageBuffer image) {
    final int[] pixels = image.getPixels();
    int count = 0;
    for (final int pixel : pixels) {
      if (pixel != BLACK_ARGB) {
        count++;
      }
    }

    return count;
  }

  @Test
  void shouldDrawCircles() {
    try (final ImageBuffer image = Images.solid(SHAPE_IMAGE_SIZE, SHAPE_IMAGE_SIZE, BLACK_ARGB)) {
      final CircleFilter filter = new CircleFilter(4, 6, 3, WHITE);
      final boolean modified = filter.applyFilter(image);
      final int right = pixelAt(image, 7, 6);
      final int left = pixelAt(image, 1, 6);
      final int top = pixelAt(image, 4, 3);
      final int center = pixelAt(image, 4, 6);
      final int farAway = pixelAt(image, 10, 0);
      assertTrue(modified);
      assertEquals(WHITE_ARGB, right);
      assertEquals(WHITE_ARGB, left);
      assertEquals(WHITE_ARGB, top);
      assertEquals(BLACK_ARGB, center, OUTLINE_ONLY_MESSAGE);
      assertEquals(BLACK_ARGB, farAway);
    }

    assertThrows(IllegalArgumentException.class, () -> new CircleFilter(0, 0, -1, WHITE));
    assertThrows(NullPointerException.class, () -> new CircleFilter(0, 0, 1, null));
  }

  @Test
  void shouldDrawACircleOfRadiusZeroAsItsCenter() {
    try (final ImageBuffer image = Images.solid(5, 5, BLACK_ARGB)) {
      final CircleFilter filter = new CircleFilter(2, 2, 0, WHITE);
      final boolean modified = filter.applyFilter(image);
      final int center = pixelAt(image, 2, 2);
      final int corner = pixelAt(image, 0, 0);
      assertTrue(modified);
      assertEquals(WHITE_ARGB, center, "OpenCV accepts a radius of 0 and draws the center");
      assertEquals(BLACK_ARGB, corner);
    }
  }

  @Test
  void shouldDrawEllipses() {
    try (final ImageBuffer image = Images.solid(SHAPE_IMAGE_SIZE, SHAPE_IMAGE_SIZE, BLACK_ARGB)) {
      final EllipseFilter filter = new EllipseFilter(5, 5, 4, 2, 0, 0, 360, WHITE);
      final boolean modified = filter.applyFilter(image);
      final int right = pixelAt(image, 9, 5);
      final int left = pixelAt(image, 1, 5);
      final int bottom = pixelAt(image, 5, 7);
      final int center = pixelAt(image, 5, 5);
      final int beyondTheShortAxis = pixelAt(image, 5, 1);
      assertTrue(modified);
      assertEquals(WHITE_ARGB, right, "the horizontal half axis is 4");
      assertEquals(WHITE_ARGB, left);
      assertEquals(WHITE_ARGB, bottom, "the vertical half axis is 2");
      assertEquals(BLACK_ARGB, center);
      assertEquals(BLACK_ARGB, beyondTheShortAxis);
    }

    assertThrows(IllegalArgumentException.class, () -> new EllipseFilter(0, 0, 0, 1, 0, 0, 360, WHITE));
    assertThrows(IllegalArgumentException.class, () -> new EllipseFilter(0, 0, 1, 0, 0, 0, 360, WHITE));
    assertThrows(NullPointerException.class, () -> new EllipseFilter(0, 0, 1, 1, 0, 0, 360, null));
  }

  @Test
  void shouldTurnTheEllipseAndDrawOnlyItsArc() {
    try (
      final ImageBuffer turned = Images.solid(SHAPE_IMAGE_SIZE, SHAPE_IMAGE_SIZE, BLACK_ARGB);
      final ImageBuffer arc = Images.solid(SHAPE_IMAGE_SIZE, SHAPE_IMAGE_SIZE, BLACK_ARGB)
    ) {
      final EllipseFilter quarterTurn = new EllipseFilter(5, 5, 4, 2, 90, 0, 360, WHITE);
      final EllipseFilter lowerHalf = new EllipseFilter(5, 5, 4, 2, 0, 0, 180, WHITE);
      quarterTurn.applyFilter(turned);
      lowerHalf.applyFilter(arc);
      final int turnedTop = pixelAt(turned, 5, 1);
      final int turnedRight = pixelAt(turned, 9, 5);
      final int arcBottom = pixelAt(arc, 5, 7);
      final int arcTop = pixelAt(arc, 5, 3);
      assertEquals(WHITE_ARGB, turnedTop, "a quarter turn makes the half axis of 4 vertical");
      assertEquals(BLACK_ARGB, turnedRight);
      assertEquals(WHITE_ARGB, arcBottom, "the arc from 0 to 180 degrees runs clockwise through the bottom");
      assertEquals(BLACK_ARGB, arcTop, "and leaves the top of the ellipse out");
    }
  }

  @Test
  void shouldDrawLines() {
    try (final ImageBuffer image = Images.solid(5, 3, BLACK_ARGB)) {
      final LineFilter filter = new LineFilter(0, 1, 4, 1, WHITE);
      final boolean modified = filter.applyFilter(image);
      final int start = pixelAt(image, 0, 1);
      final int end = pixelAt(image, 4, 1);
      final int above = pixelAt(image, 2, 0);
      assertTrue(modified, CHANGE_REPORTED_MESSAGE);
      assertEquals(WHITE_ARGB, start);
      assertEquals(WHITE_ARGB, end);
      assertEquals(BLACK_ARGB, above);
    }

    assertThrows(NullPointerException.class, () -> new LineFilter(0, 0, 1, 1, null));
  }

  @Test
  void shouldDrawRectangleOutlines() {
    try (final ImageBuffer image = Images.solid(6, 6, BLACK_ARGB)) {
      final RectangleFilter filter = new RectangleFilter(1, 1, 3, 3, WHITE);
      final boolean modified = filter.applyFilter(image);
      assertTrue(modified, CHANGE_REPORTED_MESSAGE);

      final int corner = pixelAt(image, 1, 1);
      final int oppositeCorner = pixelAt(image, 3, 3);
      final int center = pixelAt(image, 2, 2);
      final int outside = pixelAt(image, 0, 0);
      final int rightOfRectangle = pixelAt(image, 4, 1);
      final int belowRectangle = pixelAt(image, 1, 4);
      assertEquals(WHITE_ARGB, corner);
      assertEquals(WHITE_ARGB, oppositeCorner, "a rectangle at 1 with a width of 3 ends at 3");
      assertEquals(BLACK_ARGB, center, OUTLINE_ONLY_MESSAGE);
      assertEquals(BLACK_ARGB, outside);
      assertEquals(BLACK_ARGB, rightOfRectangle, "a width of 3 covers three columns");
      assertEquals(BLACK_ARGB, belowRectangle, "a height of 3 covers three rows");
    }

    assertThrows(IllegalArgumentException.class, () -> new RectangleFilter(0, 0, 0, 1, WHITE));
    assertThrows(IllegalArgumentException.class, () -> new RectangleFilter(0, 0, 1, 0, WHITE));
    assertThrows(NullPointerException.class, () -> new RectangleFilter(0, 0, 1, 1, null));
  }

  @Test
  void shouldCutOffARectangleThatReachesPastTheLastColumnAndRow() {
    try (final ImageBuffer image = Images.solid(6, 6, BLACK_ARGB)) {
      final RectangleFilter filter = new RectangleFilter(2, 2, Integer.MAX_VALUE, Integer.MAX_VALUE, WHITE);
      final boolean modified = filter.applyFilter(image);
      final int topEdgeAtTheRight = pixelAt(image, 5, 2);
      final int leftEdgeAtTheBottom = pixelAt(image, 2, 5);
      final int leftOfRectangle = pixelAt(image, 1, 2);
      final int aboveRectangle = pixelAt(image, 2, 1);
      assertTrue(modified);
      assertEquals(WHITE_ARGB, topEdgeAtTheRight, "the top edge runs to the right edge of the frame");
      assertEquals(WHITE_ARGB, leftEdgeAtTheBottom, "the left edge runs to the bottom of the frame");
      assertEquals(BLACK_ARGB, leftOfRectangle, "nothing is drawn left of the rectangle");
      assertEquals(BLACK_ARGB, aboveRectangle, "nothing is drawn above the rectangle");
    }
  }

  @Test
  void shouldDrawText() {
    final TextFilter filter = new TextFilter("MCAV", 2, 20, TextFilter.DEFAULT_FONT, 0.8, WHITE);
    try (
      final ImageBuffer image = Images.solid(80, 30, BLACK_ARGB);
      final Scalar black = new Scalar(0.0);
      final Scalar white = new Scalar(CHANNEL_MAXIMUM, CHANNEL_MAXIMUM, CHANNEL_MAXIMUM, 0.0);
      final Point baseline = new Point(2, 20);
      final Mat expected = new Mat(30, 80, opencv_core.CV_8UC3, black)
    ) {
      final boolean modified = filter.applyFilter(image);
      final int drawn = countNonBlack(image);
      assertTrue(modified);
      final boolean anythingDrawn = drawn > 0;
      assertTrue(anythingDrawn);
      opencv_imgproc.putText(expected, "MCAV", baseline, opencv_imgproc.FONT_HERSHEY_SIMPLEX, 0.8, white);
      final ByteBuffer expectedPixels = expected.createBuffer();
      final ByteBuffer pixels = image.getData();
      assertEquals(expectedPixels, pixels, "the text, baseline, size and color must match");
    }

    assertThrows(NullPointerException.class, () -> new TextFilter(null, 0, 0, TextFilter.DEFAULT_FONT, 1.0, WHITE));
    assertThrows(NullPointerException.class, () -> new TextFilter("x", 0, 0, TextFilter.DEFAULT_FONT, 1.0, null));
    assertThrows(IllegalArgumentException.class, () -> new TextFilter("x", 0, 0, TextFilter.DEFAULT_FONT, 0.0, WHITE));
    assertThrows(IllegalArgumentException.class, () -> new TextFilter("x", 0, 0, TextFilter.DEFAULT_FONT, Double.NaN, WHITE));
  }

  @Test
  void shouldFillRegionsClampedToTheFrame() {
    try (final ImageBuffer image = Images.solid(REGION_IMAGE_WIDTH, REGION_IMAGE_HEIGHT, BLACK_ARGB)) {
      final RegionScalarFilter topLeft = new RegionScalarFilter(0, 0, 2, 1, WHITE);
      final RegionScalarFilter clamped = new RegionScalarFilter(2, 1, 5, 5, WHITE);
      final boolean topLeftModified = topLeft.applyFilter(image);
      final boolean clampedModified = clamped.applyFilter(image);
      assertTrue(topLeftModified, "a region inside the frame reports the change");
      assertTrue(clampedModified, "and so does a region that only reaches into the frame");

      final int first = pixelAt(image, 0, 0);
      final int second = pixelAt(image, 1, 0);
      final int third = pixelAt(image, 2, 0);
      final int clampedCorner = pixelAt(image, 2, 1);
      final int untouched = pixelAt(image, 0, 1);
      assertEquals(WHITE_ARGB, first);
      assertEquals(WHITE_ARGB, second);
      assertEquals(BLACK_ARGB, third);
      assertEquals(WHITE_ARGB, clampedCorner);
      assertEquals(BLACK_ARGB, untouched);
    }
  }

  @Test
  void shouldChangeNothingForRegionsOutsideTheFrame() {
    try (final ImageBuffer image = Images.solid(REGION_IMAGE_WIDTH, REGION_IMAGE_HEIGHT, BLACK_ARGB)) {
      final RegionScalarFilter right = new RegionScalarFilter(3, 0, 1, 1, WHITE);
      final RegionScalarFilter below = new RegionScalarFilter(0, 2, 1, 1, WHITE);
      final ByteBuffer before = ByteBuffer.allocate(image.getData().remaining()).put(image.getData()).flip();
      final boolean rightModified = right.applyFilter(image);
      final ByteBuffer afterRight = image.getData();
      assertEquals(before, afterRight);

      final boolean belowModified = below.applyFilter(image);
      final ByteBuffer afterBelow = image.getData();
      assertEquals(before, afterBelow);
      assertFalse(rightModified);
      assertFalse(belowModified);
    }

    assertThrows(IllegalArgumentException.class, () -> new RegionScalarFilter(-1, 0, 1, 1, WHITE));
    assertThrows(IllegalArgumentException.class, () -> new RegionScalarFilter(0, -1, 1, 1, WHITE));
    assertThrows(IllegalArgumentException.class, () -> new RegionScalarFilter(0, 0, 0, 1, WHITE));
    assertThrows(IllegalArgumentException.class, () -> new RegionScalarFilter(0, 0, 1, 0, WHITE));
    assertThrows(NullPointerException.class, () -> new RegionScalarFilter(0, 0, 1, 1, null));
  }

  @Test
  void shouldOverlayImagesClampedToTheFrame() {
    try (
      final ImageBuffer overlay = Images.solid(OVERLAY_SIZE, OVERLAY_SIZE, RED_ARGB);
      final ImageBuffer image = Images.solid(OVERLAY_FRAME_SIZE, OVERLAY_FRAME_SIZE, BLUE_ARGB)
    ) {
      final OverlayImageFilter filter = new OverlayImageFilter(overlay, 3, 3);
      final boolean modified = filter.applyFilter(image);
      final int covered = pixelAt(image, 3, 3);
      final int uncovered = pixelAt(image, 2, 3);
      assertTrue(modified);
      assertEquals(RED_ARGB, covered);
      assertEquals(BLUE_ARGB, uncovered);
    }
  }

  @Test
  void shouldBlendItsOwnCopyOfABgraOverlay() {
    final Mat overlay = new Mat(1, OVERLAY_SIZE, opencv_core.CV_8UC4);
    final byte[] pixels = { 0, 0, (byte) CHANNEL_MAXIMUM, 96, 0, (byte) CHANNEL_MAXIMUM, 0, 0 };
    final BytePointer data = overlay.data();
    data.put(pixels);
    final OverlayImageFilter filter;
    try {
      filter = new OverlayImageFilter(overlay, 0, 0);
    } finally {
      overlay.release();
    }

    try (final ImageBuffer image = Images.solid(OVERLAY_SIZE, 1, BLUE_ARGB)) {
      final boolean modified = filter.applyFilter(image);
      final double[] blended = image.getPixel(0, 0);
      final double[] transparent = image.getPixel(1, 0);
      final double[] expectedBlended = { 159.0, 0.0, 96.0 };
      final double[] expectedTransparent = { CHANNEL_MAXIMUM, 0.0, 0.0 };
      assertTrue(modified);
      assertArrayEquals(expectedBlended, blended);
      assertArrayEquals(expectedTransparent, transparent);
    }
  }

  @Test
  void shouldOverlayBgraImagesClampedToTheFrame() {
    try (
      final Scalar red = new Scalar(0.0, 0.0, CHANNEL_MAXIMUM, CHANNEL_MAXIMUM);
      final Mat overlay = new Mat(OVERLAY_SIZE, OVERLAY_SIZE, opencv_core.CV_8UC4, red);
      final ImageBuffer image = Images.solid(OVERLAY_FRAME_SIZE, OVERLAY_FRAME_SIZE, BLUE_ARGB)
    ) {
      final OverlayImageFilter filter = new OverlayImageFilter(overlay, 3, 3);
      final boolean modified = filter.applyFilter(image);
      final int covered = pixelAt(image, 3, 3);
      final int uncovered = pixelAt(image, 2, 3);
      assertTrue(modified);
      assertEquals(RED_ARGB, covered);
      assertEquals(BLUE_ARGB, uncovered);
    }
  }

  @Test
  void shouldRejectInvalidBgraOverlaysAndOffsets() {
    try (
      final Mat bgr = new Mat(1, 1, opencv_core.CV_8UC3);
      final Mat sixteenBit = new Mat(1, 1, opencv_core.CV_16UC4);
      final Mat bgra = new Mat(1, 1, opencv_core.CV_8UC4)
    ) {
      assertThrows(IllegalArgumentException.class, () -> new OverlayImageFilter(bgr, 0, 0));
      assertThrows(IllegalArgumentException.class, () -> new OverlayImageFilter(sixteenBit, 0, 0));
      assertThrows(IllegalArgumentException.class, () -> new OverlayImageFilter(bgra, -1, 0));
      assertThrows(IllegalArgumentException.class, () -> new OverlayImageFilter(bgra, 0, -1));
    }

    assertThrows(NullPointerException.class, () -> new OverlayImageFilter((Mat) null, 0, 0));
  }

  @Test
  void shouldRejectAnEmptyBgraOverlay() {
    try (final Mat empty = new Mat(0, 0, opencv_core.CV_8UC4)) {
      assertThrows(IllegalArgumentException.class, () -> new OverlayImageFilter(empty, 0, 0));
    }
  }

  @Test
  void shouldOverlayItsOwnCopyOfTheImageAndRejectAReleasedImage() {
    final ImageBuffer overlay = Images.solid(OVERLAY_SIZE, OVERLAY_SIZE, RED_ARGB);
    final OverlayImageFilter filter = new OverlayImageFilter(overlay, 0, 0);
    overlay.close();

    try (final ImageBuffer image = Images.solid(OVERLAY_FRAME_SIZE, OVERLAY_FRAME_SIZE, BLUE_ARGB)) {
      final boolean modified = filter.applyFilter(image);
      final int covered = pixelAt(image, 1, 1);
      final int uncovered = pixelAt(image, 2, 2);
      assertTrue(modified);
      assertEquals(RED_ARGB, covered, "the filter draws its own copy of the image");
      assertEquals(BLUE_ARGB, uncovered);
    }

    assertThrows(IllegalStateException.class, () -> new OverlayImageFilter(overlay, 0, 0));
  }

  @Test
  void shouldOverlayOutsideTheFrameChangeNothing() {
    try (
      final ImageBuffer overlay = Images.solid(OVERLAY_SIZE, OVERLAY_SIZE, RED_ARGB);
      final ImageBuffer image = Images.solid(OVERLAY_FRAME_SIZE, OVERLAY_FRAME_SIZE, BLUE_ARGB)
    ) {
      final OverlayImageFilter right = new OverlayImageFilter(overlay, 4, 0);
      final OverlayImageFilter below = new OverlayImageFilter(overlay, 0, 4);
      final ByteBuffer before = ByteBuffer.allocate(image.getData().remaining()).put(image.getData()).flip();
      final boolean rightModified = right.applyFilter(image);
      final ByteBuffer afterRight = image.getData();
      assertEquals(before, afterRight);
      final boolean belowModified = below.applyFilter(image);
      final ByteBuffer afterBelow = image.getData();
      assertEquals(before, afterBelow);
      assertFalse(rightModified);
      assertFalse(belowModified);
      assertThrows(IllegalArgumentException.class, () -> new OverlayImageFilter(overlay, -1, 0));
      assertThrows(IllegalArgumentException.class, () -> new OverlayImageFilter(overlay, 0, -1));
    }

    assertThrows(NullPointerException.class, () -> new OverlayImageFilter((ImageBuffer) null, 0, 0));
  }

  @Test
  void shouldOverlayAcceptImagesThatAreNotBackedByAMat() {
    final ImageBuffer overlay = mock(ImageBuffer.class);
    when(overlay.getWidth()).thenReturn(1);
    when(overlay.getHeight()).thenReturn(1);
    when(overlay.getPixels()).thenReturn(new int[] { 0xFF00FF00 });
    try (final ImageBuffer image = Images.solid(2, 2, BLACK_ARGB)) {
      final OverlayImageFilter filter = new OverlayImageFilter(overlay, 1, 1);
      filter.applyFilter(image);
      final int covered = pixelAt(image, 1, 1);
      assertEquals(0xFF00FF00, covered);
    }
  }

  @Test
  void shouldBlankTheFrameWithAZeroFilter() {
    try (final ImageBuffer image = Images.solid(2, 2, WHITE_ARGB)) {
      final ZeroFilter filter = new ZeroFilter();
      final boolean modified = filter.applyFilter(image);
      final int remaining = countNonBlack(image);
      assertTrue(modified, CHANGE_REPORTED_MESSAGE);
      assertEquals(0, remaining);
    }
  }
}
