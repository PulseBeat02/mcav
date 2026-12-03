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
package me.brandonli.mcav.media.source.file;

import com.google.common.base.Preconditions;
import java.nio.file.Path;
import me.brandonli.mcav.media.source.SourceDetector;
import me.brandonli.mcav.utils.SourceUtils;

/**
 * Detects paths of existing regular files. Existence does not establish that a player can decode them.
 *
 * <p>This class is stateless and thread-safe.
 *
 * @since 1.0.0
 */
public final class FileSourceDetector implements SourceDetector<FileSource> {

  private static final String RESOURCE_NULL_MESSAGE = "Resource must not be null!";

  /**
   * Creates a detector.
   *
   * @since 1.0.0
   */
  public FileSourceDetector() {}

  /**
   * Returns whether the string is the path of an existing regular file.
   *
   * @param resource the string entered by a user
   * @return true if {@link #createSource(String)} can create a source from it
   * @throws NullPointerException if {@code resource} is null
   * @since 1.0.0
   */
  @Override
  public boolean isDetectedSource(final String resource) {
    Preconditions.checkNotNull(resource, RESOURCE_NULL_MESSAGE);

    return SourceUtils.isPath(resource);
  }

  /**
   * Creates a file source for the path the string holds.
   *
   * @param resource the string entered by a user
   * @return the source
   * @throws java.nio.file.InvalidPathException if the string is not a valid path on this file system
   * @throws NullPointerException               if {@code resource} is null
   * @since 1.0.0
   */
  @Override
  public FileSource createSource(final String resource) {
    Preconditions.checkNotNull(resource, RESOURCE_NULL_MESSAGE);

    final Path path = Path.of(resource);
    return FileSource.path(path);
  }

  /**
   * Returns {@link SourceDetector#HIGH_PRIORITY}, so the path of an existing regular file wins over a URI reading of the same string.
   *
   * @return the priority, higher wins
   * @since 1.0.0
   */
  @Override
  public int getPriority() {
    return SourceDetector.HIGH_PRIORITY;
  }
}
