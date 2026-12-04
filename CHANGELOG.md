# Changelog


## [Unreleased] - ReleaseDate

### Added

### Changed

### Removed

### Fixed

- `RCC` box test could report an intersecting box as outside because `RCC::func`
  returned a weighted-average gradient instead of the active term's gradient
  ([#549](https://github.com/MC-kit/mckit/issues/549)). The surface cache fields
  are now initialized as well.

## [0.6.13]

## 0.6.12
All versions prior to 0.6.13 are untracked.

### See raw changes on github
  - [Unreleased](https://github.com/MC-kit/mckit/compare/v1.0.0...HEAD)
  - [2.0.0](https://github.com/MC-kit/mckit/compare/v1.3.0...v2.0.0)


# Acknowledgements

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).
