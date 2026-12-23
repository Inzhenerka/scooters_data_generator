# CHANGELOG

<!-- version list -->

## v2.2.0 (2026-12-23)

### Features

- Add a new version of the trips with mistakes
  ([`5c077b3`](https://github.com/Inzhenerka/scooters_data_generator/commit/5c077b35d4afda940a94f7d3b780971cf8585da5))


## v2.1.0 (2026-12-22)

### Continuous Integration

- Update uv.lock in the release commit
  ([`7df5dd7`](https://github.com/Inzhenerka/scooters_data_generator/commit/7df5dd795494775809f634cd08dafa4c1b7e69c0))

### Documentation

- Add the license
  ([`7d37633`](https://github.com/Inzhenerka/scooters_data_generator/commit/7d3763395ccf0d0102c43b96cc2fe39438e3ebce))

- Add the Roulissimo name and logo
  ([`628c6ae`](https://github.com/Inzhenerka/scooters_data_generator/commit/628c6aef810c61de3d342b9b9e40be40ef91e1c1))

- Remove the data bot link
  ([`9a19ff9`](https://github.com/Inzhenerka/scooters_data_generator/commit/9a19ff93811a8f7b7aeafd6bf612c688fb473b46))

### Features

- Add metadata to the dataset
  ([`ce51ff9`](https://github.com/Inzhenerka/scooters_data_generator/commit/ce51ff988f4027ef37850d3133fa9f35755841a4))


## v2.0.1 (2026-12-22)

### Bug Fixes

- Attach the reports to the release as separate files
  ([`9b32e6b`](https://github.com/Inzhenerka/scooters_data_generator/commit/9b32e6b4ebb3e4299ccf8fb7f19fe4726fe9772b))


## v2.0.0 (2026-12-22)

### Bug Fixes

- Make birth dates independent of the computer time zone
  ([`7d2cc9b`](https://github.com/Inzhenerka/scooters_data_generator/commit/7d2cc9b4f12913554b9ef538d90f62757afc969e))

- Make birth dates independent of the run date
  ([`5933715`](https://github.com/Inzhenerka/scooters_data_generator/commit/59337152083bb6eeabda6ed63cfceff3326f82f4))

### Build System

- Migrate project to uv build
  ([`cc79bf7`](https://github.com/Inzhenerka/scooters_data_generator/commit/cc79bf7c8b207c62b5b3d3e9ab3781614b8dafd6))

- Upgrade to python 3.13 and update dependencies
  ([`3393021`](https://github.com/Inzhenerka/scooters_data_generator/commit/33930217858d3618564f6e285330348a22a12ccc))

### Chores

- Prepare weather
  ([`b48c204`](https://github.com/Inzhenerka/scooters_data_generator/commit/b48c204d01873bca442b1eadcb0516dbc072efa2))

- Update docs
  ([`c5918ab`](https://github.com/Inzhenerka/scooters_data_generator/commit/c5918ab5c775346bcca95e516b8d01c1d9aa6a91))

### Continuous Integration

- Check the code and update the reports and changelog on release
  ([`e302937`](https://github.com/Inzhenerka/scooters_data_generator/commit/e302937a2ae980fb82fc68ac79bf11dd9f520c33))

- Generate the dataset and attach it to the release
  ([`c3f7c82`](https://github.com/Inzhenerka/scooters_data_generator/commit/c3f7c82ea123ac57e6e156c6acbae5e17176adb0))

- Update release actions, add ruff and ty
  ([`9068eb1`](https://github.com/Inzhenerka/scooters_data_generator/commit/9068eb1578590d5e5eed5903c15022d2b7d78183))

### Documentation

- Add data links
  ([`df3b31f`](https://github.com/Inzhenerka/scooters_data_generator/commit/df3b31f9bdfd8fcc1f3a62735c1cb8b816e1b05d))

- Add uploader links
  ([`578d50c`](https://github.com/Inzhenerka/scooters_data_generator/commit/578d50c99f780bcecc49f55b10402cfb12970dca))

### Features

- Add business and user reports
  ([`7466d23`](https://github.com/Inzhenerka/scooters_data_generator/commit/7466d23cdac6d8b47bea40b6358a485ca8450af5))

- Add course files and data requirements
  ([`087e02f`](https://github.com/Inzhenerka/scooters_data_generator/commit/087e02f8ff036aa1c2f266a9b6a03ca2faee45ea))

- Add dataset report with trip map to README
  ([`a181cbd`](https://github.com/Inzhenerka/scooters_data_generator/commit/a181cbd2c0916114bca1321be5e418730edb809a))

- Add DuckDB database and poe tasks, fix missing last day
  ([`e58ee8a`](https://github.com/Inzhenerka/scooters_data_generator/commit/e58ee8a626dead58357a36ce6d2f811c144023ed))

- Add festive nights
  ([`c1bba3a`](https://github.com/Inzhenerka/scooters_data_generator/commit/c1bba3abe3a45e4b988a70175410d12ca45a0ba9))

- Generate Paris dataset instead of Moscow
  ([`d9c8706`](https://github.com/Inzhenerka/scooters_data_generator/commit/d9c8706067b5e0322ab50ccf9cccad87d6c0fa07))

- Make user behavior more realistic and move settings to pyproject.toml
  ([`596e09e`](https://github.com/Inzhenerka/scooters_data_generator/commit/596e09e46464cd78897c4e0215c597206559330e))

- Make weekend and night trips more realistic
  ([`19b02d4`](https://github.com/Inzhenerka/scooters_data_generator/commit/19b02d4413de56f78d1de1c0d969067963d15d10))

### Performance Improvements

- Precompute parking distances and cache routes
  ([`045376b`](https://github.com/Inzhenerka/scooters_data_generator/commit/045376bdaf33e75c5ab425ef03b706136c80a492))

### Refactoring

- Clean up dataset builder and document script order
  ([`a674d6c`](https://github.com/Inzhenerka/scooters_data_generator/commit/a674d6c129bca581629df311b4a65a9868c1b604))

- Generate only course data and drop transport.mos.ru
  ([`331cdf4`](https://github.com/Inzhenerka/scooters_data_generator/commit/331cdf480e314b9039ad43e77d4660d81b5fcf9c))

- Remove database upload
  ([`c57628b`](https://github.com/Inzhenerka/scooters_data_generator/commit/c57628b2049b9f784b89971fbf1956acd4ad0a3d))

- Store the map in the repository and remove the course folder
  ([`d4e04b4`](https://github.com/Inzhenerka/scooters_data_generator/commit/d4e04b482f6dffe15ed07eff2d03e2a247069e6e))


## v1.1.0 (2024-04-18)

### Feature

* feat: prepare events ([`fdebaee`](https://github.com/Inzhenerka/scooters_data_generator/commit/fdebaeef64bf0eb534555980bc082b9c0f4e6d40))


## v1.0.1 (2024-04-02)

### Fix

* fix(trips): rename cost to price ([`7fded01`](https://github.com/Inzhenerka/scooters_data_generator/commit/7fded01bd63b1a927c77a4b025bdc34595d8b315))


## v1.0.0 (2024-04-01)

### Breaking

* feat!: create users table ([`2d8d495`](https://github.com/Inzhenerka/scooters_data_generator/commit/2d8d49507788742d73110a46686af2a45e40e869))

### Documentation

* docs: add course link ([`97b77ef`](https://github.com/Inzhenerka/scooters_data_generator/commit/97b77eff9cbe9933341798c252113bf531c2befa))


## v0.1.2 (2024-03-31)

### Fix

* fix: semantic release ([`f981491`](https://github.com/Inzhenerka/scooters_data_generator/commit/f981491f670ab1a45923127ebc4a4f06bb2f57b1))


## v0.1.1 (2024-03-31)

### Fix

* fix(sim): start ride time ([`3a148ce`](https://github.com/Inzhenerka/scooters_data_generator/commit/3a148cebe1a3db42c3d13f9ca7448e0c3116566a))


## v0.1.0 (2024-03-31)

### Ci

* ci: create release ([`609f5b4`](https://github.com/Inzhenerka/scooters_data_generator/commit/609f5b482235b412d96c30f8dc95a624e0a4e40e))

### Feature

* feat: simulate rides and dump data to database ([`1773820`](https://github.com/Inzhenerka/scooters_data_generator/commit/177382061f90a3dd7b68c404f0d021ea11fd1edd))

* feat: prepare input data and trips ([`e5a306e`](https://github.com/Inzhenerka/scooters_data_generator/commit/e5a306e47b324ae830100876676c42f0340d9108))
