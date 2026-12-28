# Changelog

## [0.4.1](https://github.com/svalbard-watch/swi-metobs-caching/compare/0.4.0...0.4.1) (2026-12-28)


### Bug Fixes

* **deps:** bump the weekly-deps group with 3 updates ([#65](https://github.com/svalbard-watch/swi-metobs-caching/issues/65)) ([8787259](https://github.com/svalbard-watch/swi-metobs-caching/commit/878725938ba5668b6861f8b4a4a8d41d98a74d78))

## [0.4.0](https://github.com/svalbard-watch/swi-metobs-caching/compare/0.3.4...0.4.0) (2026-12-25)


### Features

* ping a monitoring endpoint after each successful run ([dbbf3c1](https://github.com/svalbard-watch/swi-metobs-caching/commit/dbbf3c1065dba713249a36c4996588725a845be5))
* ping a monitoring endpoint after each successful run ([a7ced30](https://github.com/svalbard-watch/swi-metobs-caching/commit/a7ced30d85002a93d30eddfb9c2924712533c496)), refs [#62](https://github.com/svalbard-watch/swi-metobs-caching/issues/62)


### Bug Fixes

* **deps:** bump svalbard-watch/swi-cron-base ([#60](https://github.com/svalbard-watch/swi-metobs-caching/issues/60)) ([0f913f1](https://github.com/svalbard-watch/swi-metobs-caching/commit/0f913f1afda20fdf1fc102f7ea4d296214f6c129))

## [0.3.4](https://github.com/svalbard-watch/swi-metobs-caching/compare/0.3.3...0.3.4) (2026-12-21)


### Bug Fixes

* **docker:** rebuild the image for OS security fixes ([0cb5aad](https://github.com/svalbard-watch/swi-metobs-caching/commit/0cb5aad01dc7598961cde7aea0940e2ee470d9c3))
* **docker:** rebuild the image for OS security fixes ([f9bcbff](https://github.com/svalbard-watch/swi-metobs-caching/commit/f9bcbffcb259505727cf4e088a8510ee37193ee9))

## [0.3.3](https://github.com/svalbard-watch/swi-metobs-caching/compare/0.3.2...0.3.3) (2026-12-14)


### Bug Fixes

* **deps:** bump svalbard-watch/swi-cron-base ([#56](https://github.com/svalbard-watch/swi-metobs-caching/issues/56)) ([e378e33](https://github.com/svalbard-watch/swi-metobs-caching/commit/e378e330aa7dc02faf67c87bbd76dc1378c76dd7))

## [0.3.2](https://github.com/svalbard-watch/swi-metobs-caching/compare/0.3.1...0.3.2) (2026-12-08)


### Bug Fixes

* **deps:** bump filelock from 4.2.10 to 4.3.0 ([#53](https://github.com/svalbard-watch/swi-metobs-caching/issues/53)) ([7d87307](https://github.com/svalbard-watch/swi-metobs-caching/commit/7d873078501298d6f4e35fd2cac1afc52de0b517))
* **deps:** bump the weekly-deps group with 6 updates ([#54](https://github.com/svalbard-watch/swi-metobs-caching/issues/54)) ([ef529fe](https://github.com/svalbard-watch/swi-metobs-caching/commit/ef529fe32a674452aad69ea2d2dc257bf8472afe))

## [0.3.1](https://github.com/svalbard-watch/swi-metobs-caching/compare/0.3.0...0.3.1) (2026-12-07)


### Bug Fixes

* **docker:** upgrade OS packages in the runtime image ([02a97c1](https://github.com/svalbard-watch/swi-metobs-caching/commit/02a97c1cab3aaca2c16f0abed8799fe1cd2e910a))
* **holfuy:** keep zero readings and partial hours; raise test coverage to 95% and gate it ([e69d711](https://github.com/svalbard-watch/swi-metobs-caching/commit/e69d71177a4d93ad82a0269437f04e7fbefceff6))
* **holfuy:** keep zero readings and partially reported hours ([990d552](https://github.com/svalbard-watch/swi-metobs-caching/commit/990d55247ec40b1dbaccd74a03dd20b7d0ee4b72))

## [0.3.0](https://github.com/svalbard-watch/swi-metobs-caching/compare/0.2.0...0.3.0) (2026-11-21)


### Features

* **docker:** build on swi-cron-base ([10bb66a](https://github.com/svalbard-watch/swi-metobs-caching/commit/10bb66a0aaeeea7da345101c382fac8b6795fded))
* **docker:** build on swi-cron-base ([e5f701b](https://github.com/svalbard-watch/swi-metobs-caching/commit/e5f701b87a7703d18e019fbd0f69afa028445f32))


### Bug Fixes

* clone the station configuration from the svalbard-watch organisation ([1b21bfe](https://github.com/svalbard-watch/swi-metobs-caching/commit/1b21bfe383d8981706ab3dd8406ed0c953162b74))
* **docker:** remove pip again after copying the builder's packages ([6194b50](https://github.com/svalbard-watch/swi-metobs-caching/commit/6194b50ede67d8f43455ec543dc12e5d42dc958a))

## [0.2.0](https://github.com/svalbard-watch/swi-metobs-caching/compare/0.1.0...0.2.0) (2026-11-12)


### Features

* add apply_qc to drop sentinel and out-of-range values ([8791d00](https://github.com/svalbard-watch/swi-metobs-caching/commit/8791d00139ec849d00483da463c6e6e2cff6bd3f))
* add IWOOSNetcdfSource for IWOOS buoys on THREDDS ([e74f3e3](https://github.com/svalbard-watch/swi-metobs-caching/commit/e74f3e3a463fa021010b00515ef338a79f6762c6))
* add UNISPortalSource for the UNIS observations portal ([281ab08](https://github.com/svalbard-watch/swi-metobs-caching/commit/281ab081a34383e40ad3e4818ac98467df64bb00))
* filter implausible IWOOS readings and collapse the thermistor string ([55118e0](https://github.com/svalbard-watch/swi-metobs-caching/commit/55118e04c8939b0a08f720f46449f122cef5b833))
* IWOOS buoys and UNIS portal data sources, with minimal QC ([ff787c6](https://github.com/svalbard-watch/swi-metobs-caching/commit/ff787c6ab6ca224c3b3cb11178cd9f906e0f0e88))
* load variable limits from the variable catalogue ([0f6aa4a](https://github.com/svalbard-watch/swi-metobs-caching/commit/0f6aa4a0f37a2853a2f5a90a7278e9e566b2f8a0))


### Bug Fixes

* do not abort hourly caching when one station fails ([4389687](https://github.com/svalbard-watch/swi-metobs-caching/commit/438968776c0fbe0330dd275889f4f6fb47e1c27b))
* **docker:** apply Debian security updates in the runtime image ([4231668](https://github.com/svalbard-watch/swi-metobs-caching/commit/423166855e2cbfc9b814909457b869d9b86f5cb5))
* return UTC-aware indexes from the IWOOS and UNIS sources ([161e201](https://github.com/svalbard-watch/swi-metobs-caching/commit/161e201332d12235fd0cfd30a7f04012becb23c0))

## [0.1.0](https://github.com/UNIS-Svalbard-Weather-Information/swi-metobs-caching/compare/0.0.6...0.1.0) (2026-10-12)


### Features

* **docker:** run the cron job as an unprivileged user ([4b6d417](https://github.com/UNIS-Svalbard-Weather-Information/swi-metobs-caching/commit/4b6d417c2de659a3edf3388e0354f9e4d5bab114))
* **docker:** run the cron job as an unprivileged user ([c517542](https://github.com/UNIS-Svalbard-Weather-Information/swi-metobs-caching/commit/c517542593eb68171cdda070e7d1a89e09af95a6))

## [0.0.6](https://github.com/UNIS-Svalbard-Weather-Information/swi-metobs-caching/compare/0.0.5...0.0.6) (2026-10-11)


### Bug Fixes

* **deps:** refresh uv.lock to current releases ([a6e8c5c](https://github.com/UNIS-Svalbard-Weather-Information/swi-metobs-caching/commit/a6e8c5c029e6bf2fca0e07699e2859ccbfd30453))

## [0.0.5](https://github.com/UNIS-Svalbard-Weather-Information/swi-metobs-caching/compare/0.0.4...0.0.5) (2026-08-29)


### Bug Fixes

* publish images as a same-run job instead of a separate tag trigger ([450ffdb](https://github.com/UNIS-Svalbard-Weather-Information/swi-metobs-caching/commit/450ffdbcf9a233d1fa2e4d35cfbddb88d468bbef))

## [0.0.4](https://github.com/UNIS-Svalbard-Weather-Information/swi-metobs-caching/compare/0.0.3...0.0.4) (2026-08-29)


### Bug Fixes

* enable Swarm cron deployment and fix coverage config ([5c0a085](https://github.com/UNIS-Svalbard-Weather-Information/swi-metobs-caching/commit/5c0a0853c055859b047ae527ee66124cc5944a31))
