# Changelog


## [Unreleased] - ReleaseDate

### Added

### Changed

### Removed

### Fixed

- `RCC` box test could report an intersecting box as outside because `RCC::func`
  returned a weighted-average gradient instead of the active term's gradient
  ([#549](https://github.com/MC-kit/mckit/issues/549)).
- Box tests no longer treat a broken optimizer run as proof that a box misses
  the surface: when the optimizer fails or returns a non-finite value, the box
  is reported as possibly intersecting instead. The surface cache fields are now
  initialized as well, and the shape/surface box-test caches are guarded by a
  mutex, since `Shape.volume` and `Shape.bounding_box` release the GIL.

## [0.6.13]

## 0.6.12
All versions prior to 0.6.13 are untracked.

### See raw changes on github
  - [Unreleased](https://github.com/MC-kit/mckit/compare/v1.0.0...HEAD)
  - [2.0.0](https://github.com/MC-kit/mckit/compare/v1.3.0...v2.0.0)


# Acknowledgements

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).
