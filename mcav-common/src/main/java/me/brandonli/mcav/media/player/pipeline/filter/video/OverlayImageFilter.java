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

import com.google.common.base.Preconditions;
import me.brandonli.mcav.media.image.ImageBuffer;
import org.bytedeco.opencv.global.opencv_core;
import org.bytedeco.opencv.global.opencv_imgproc;
import org.bytedeco.opencv.opencv_core.Mat;
import org.bytedeco.opencv.opencv_core.Rect;

/**
 * Alpha blends a fixed image on top of every frame at a fixed position. Parts of the image that extend past the
 * edge of the frame are cut off. An {@link ImageBuffer} overlay is opaque; a BGRA {@link Mat} overlay keeps its alpha.
 * The image is copied when the filter is created, so it may be released afterward.
 *
 * <p>This class is thread-safe, because it only reads the matrices it holds.
 *
 * @since 1.0.0
 */
public final class OverlayImageFilter extends MatVideoFilter {

  private static final int BGRA_CHANNELS = 4;
  private static final int ALPHA_CHANNEL_INDEX = 3;

  private static final double ALPHA_MAXIMUM = 255.0;

  private final Mat overlay;
  private final Mat weights;
  private final Mat inverseWeights;
  private final int left;
  private final int top;

  /**
   * Creates a new opaque overlay filter.
   *
   * @param overlay the image to draw
   * @param left    the x coordinate of the top left corner of the image inside the frame
   * @param top     the y coordinate of the top left corner of the image inside the frame
   * @throws IllegalArgumentException if {@code left} or {@code top} is negative
   * @throws IllegalStateException    if {@code overlay} has been released
   * @throws NullPointerException     if {@code overlay} is null
   * @since 1.0.0
   */
  public OverlayImageFilter(final ImageBuffer overlay, final int left, final int top) {
    Preconditions.checkNotNull(overlay, "Overlay must not be null!");
    Preconditions.checkArgument(left >= 0 && top >= 0, "Overlay position must not be negative!");

    this(left, top);

    try (final Mat copied = copyToMat(overlay)) {
      opencv_imgproc.cvtColor(copied, copied, opencv_imgproc.COLOR_BGR2BGRA);
      this.initializeOverlay(copied);
    }
  }

  /**
   * Creates an overlay filter that alpha blends an 8-bit, four-channel BGRA matrix onto each frame.
   * The matrix is copied, so the caller may release it after construction.
   *
   * @param overlay the 8-bit BGRA image to blend
   * @param left    the x coordinate of the top left corner of the image inside the frame
   * @param top     the y coordinate of the top left corner of the image inside the frame
   * @throws IllegalArgumentException if {@code overlay} is empty or not an 8-bit, four-channel matrix, or {@code left}
   *                                  or {@code top} is negative
   * @throws NullPointerException     if {@code overlay} is null
   * @since 1.0.0
   */
  public OverlayImageFilter(final Mat overlay, final int left, final int top) {
    Preconditions.checkNotNull(overlay, "Overlay must not be null!");
    Preconditions.checkArgument(left >= 0 && top >= 0, "Overlay position must not be negative!");

    final int depth = overlay.depth();
    final int channels = overlay.channels();
    Preconditions.checkArgument(depth == opencv_core.CV_8U && channels == BGRA_CHANNELS, "Overlay must be an 8-bit BGRA matrix!");

    final boolean empty = overlay.empty();
    Preconditions.checkArgument(!empty, "Overlay must not be empty!");

    this(left, top);
    this.initializeOverlay(overlay);
  }

  private OverlayImageFilter(final int left, final int top) {
    this.overlay = new Mat();
    this.weights = new Mat();
    this.inverseWeights = new Mat();
    this.left = left;
    this.top = top;
  }

  private void initializeOverlay(final Mat overlay) {
    try (final Mat alpha = new Mat()) {
      opencv_imgproc.cvtColor(overlay, this.overlay, opencv_imgproc.COLOR_BGRA2BGR);
      opencv_core.extractChannel(overlay, alpha, ALPHA_CHANNEL_INDEX);
      alpha.convertTo(this.weights, opencv_core.CV_32F, 1.0 / ALPHA_MAXIMUM, 0.0);
      alpha.convertTo(this.inverseWeights, opencv_core.CV_32F, -1.0 / ALPHA_MAXIMUM, 1.0);
    }
  }

  /**
   * Blends the visible part of the image into the frame in place.
   *
   * @param matrix the 8-bit BGR matrix of the frame
   * @return true if part of the image was drawn, false if the position lies outside of the frame and the frame was
   *     left untouched
   * @since 1.0.0
   */
  @Override
  protected boolean modifyMat(final Mat matrix) {
    final int overlayWidth = this.overlay.cols();
    final int overlayHeight = this.overlay.rows();
    final int frameWidth = matrix.cols();
    final int frameHeight = matrix.rows();
    final int width = Math.min(overlayWidth, frameWidth - this.left);
    final int height = Math.min(overlayHeight, frameHeight - this.top);
    if (width <= 0 || height <= 0) {
      return false;
    }

    try (
      final Rect targetRectangle = new Rect(this.left, this.top, width, height);
      final Rect sourceRectangle = new Rect(0, 0, width, height);
      final Mat target = new Mat(matrix, targetRectangle);
      final Mat source = new Mat(this.overlay, sourceRectangle);
      final Mat sourceWeights = new Mat(this.weights, sourceRectangle);
      final Mat targetWeights = new Mat(this.inverseWeights, sourceRectangle)
    ) {
      opencv_imgproc.blendLinear(source, target, sourceWeights, targetWeights, target);
    }

    return true;
  }
}
