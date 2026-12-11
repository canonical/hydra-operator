# Changelog

## [3.4.0](https://github.com/canonical/hydra-operator/compare/v3.3.0...v3.4.0) (2026-12-11)


### Features

* add OAuth client pagination and JSON export ([ff6c088](https://github.com/canonical/hydra-operator/commit/ff6c08887fdcdffb82f9d02692cab150ca4f3b92))
* OAuth client pagination and JSON export ([#677](https://github.com/canonical/hydra-operator/issues/677)) ([6254ac7](https://github.com/canonical/hydra-operator/commit/6254ac729514634e77c1b87fc83737d270510369))


### Bug Fixes

* address PR review feedback on add-secret-key and Juju 4 tests ([b710f1b](https://github.com/canonical/hydra-operator/commit/b710f1bc30fa36a211ae5e27fac22c5dfd05eec0))
* **deps:** update dependency ops to v3.10.0 ([8c75f5d](https://github.com/canonical/hydra-operator/commit/8c75f5dd948fc0f642fafe938a35d3c5326279c7))
* **deps:** update dependency ops to v3.10.0 ([#688](https://github.com/canonical/hydra-operator/issues/688)) ([88a8da0](https://github.com/canonical/hydra-operator/commit/88a8da0ba038bd633f6d509dda5c8dcfcaf28a13))
* **openspec:** resolve strict validation warnings in oauth-client-listing spec ([2012eb1](https://github.com/canonical/hydra-operator/commit/2012eb13e6feb89a2e9eb7454186d4592e498739))
* replan workload after add-secret-key action ([9955b42](https://github.com/canonical/hydra-operator/commit/9955b421e1bd855a1707275e10f52430c474f16f))
* replan workload after add-secret-key action ([#707](https://github.com/canonical/hydra-operator/issues/707)) ([fb43748](https://github.com/canonical/hydra-operator/commit/fb4374861b324eee37cb0ebd5658c53fdd9ce3e4))
* update charm dependent libs ([143de98](https://github.com/canonical/hydra-operator/commit/143de98c35e4c7fdb6cd2fd36ec18127ea566af3))

## [3.3.0](https://github.com/canonical/hydra-operator/compare/v3.2.0...v3.3.0) (2026-10-19)


### Features

* accept a list of redirect uris from oauth requirers ([4f91b2b](https://github.com/canonical/hydra-operator/commit/4f91b2b72843877da0a51b2484ec83733ef2e724)), closes [#527](https://github.com/canonical/hydra-operator/issues/527)
* accept a list of redirect uris from oauth requirers ([#643](https://github.com/canonical/hydra-operator/issues/643)) ([613ca1a](https://github.com/canonical/hydra-operator/commit/613ca1a64c729b45ffbaa4fd3f8224a3f1f252ec))


### Bug Fixes

* **deps:** update dependency charmlibs-interfaces-oauth to ~=1.2.0 ([29ec4e7](https://github.com/canonical/hydra-operator/commit/29ec4e7d473f894c5017bde91f03d4c94f0dcfc5))
* **deps:** update dependency charmlibs-interfaces-oauth to ~=1.2.0 ([#645](https://github.com/canonical/hydra-operator/issues/645)) ([7a3de75](https://github.com/canonical/hydra-operator/commit/7a3de75682cb7578f6c9edcc6393f5e443e3ff5e))
* **deps:** update dependency lightkube-models to ~=1.37.0.8 ([0d00627](https://github.com/canonical/hydra-operator/commit/0d00627d7b3bc1395cc0845f41915f6de2974362))
* **deps:** update dependency lightkube-models to ~=1.37.0.8 ([#615](https://github.com/canonical/hydra-operator/issues/615)) ([8889d21](https://github.com/canonical/hydra-operator/commit/8889d21be2587a42aa3a93710a7e20a98a336adb))
* **deps:** update dependency ops to v3.8.2 ([db6786e](https://github.com/canonical/hydra-operator/commit/db6786e755b0b8465716bba6eb81538a56696316))
* **deps:** update dependency ops to v3.8.2 ([#618](https://github.com/canonical/hydra-operator/issues/618)) ([ad43164](https://github.com/canonical/hydra-operator/commit/ad43164ee716fc00d2e6f46fee61cdab87f2f2a8))
* **deps:** update dependency ops to v3.8.3 ([867f836](https://github.com/canonical/hydra-operator/commit/867f836a491aadb9f680d4782b978450d728e5a3))
* **deps:** update dependency ops to v3.8.3 ([#644](https://github.com/canonical/hydra-operator/issues/644)) ([ba4f328](https://github.com/canonical/hydra-operator/commit/ba4f3286211c91faffb152fcfb1768f9da7d0034))
* **deps:** update dependency ops to v3.9.0 ([cb75467](https://github.com/canonical/hydra-operator/commit/cb754674c7b0d080f7448774122cc0d1263aa2c4))
* **deps:** update dependency ops to v3.9.0 ([#652](https://github.com/canonical/hydra-operator/issues/652)) ([a3f9099](https://github.com/canonical/hydra-operator/commit/a3f909906094adce2ba85ab25a7f2aaa2556f446))
* **deps:** update dependency pydantic to ~=2.14.0 ([3481dc5](https://github.com/canonical/hydra-operator/commit/3481dc5715fe735708337b1ef79e4181f7f6036c))
* **deps:** update dependency pydantic to ~=2.14.0 ([#653](https://github.com/canonical/hydra-operator/issues/653)) ([fc7bb8a](https://github.com/canonical/hydra-operator/commit/fc7bb8a625e4374d04a1fa5cf69914967444cb3e))
* reconcile database migration in the holistic handler ([40a3abb](https://github.com/canonical/hydra-operator/commit/40a3abb90ead7e5cde75964aced91cb5e113f943)), closes [#564](https://github.com/canonical/hydra-operator/issues/564)
* reconcile database migration in the holistic handler ([#647](https://github.com/canonical/hydra-operator/issues/647)) ([04d2a94](https://github.com/canonical/hydra-operator/commit/04d2a94ae4dd847caa3884ab4c7522acb92dfcb2)), closes [#564](https://github.com/canonical/hydra-operator/issues/564)
* report the migration state and handle workload failures cleanly ([0e53e75](https://github.com/canonical/hydra-operator/commit/0e53e751438b397049cb8414316736e8a6e8c521))
* report the migration state and handle workload failures cleanly ([#651](https://github.com/canonical/hydra-operator/issues/651)) ([2b9c61c](https://github.com/canonical/hydra-operator/commit/2b9c61c92bb5a96c58f708a12a2041f85a8789f7))
* **tests:** retry jwks request until traefik ingress updates ([e5c6039](https://github.com/canonical/hydra-operator/commit/e5c603952681873e15f4eef42f93d8cfd2ac804a))

## [3.2.0](https://github.com/canonical/hydra-operator/compare/v3.1.1...v3.2.0) (2026-08-17)


### Features

* support 26.04 base ([5a6f20c](https://github.com/canonical/hydra-operator/commit/5a6f20ce2d404bad8ae3449ceb6e77a3a5c59a0e))
* support 26.04 base ([#595](https://github.com/canonical/hydra-operator/issues/595)) ([f7e000b](https://github.com/canonical/hydra-operator/commit/f7e000b01f1c748ef0b632e0aca3ab227d20a68f))


### Bug Fixes

* **deps:** update dependency lightkube to v1 ([9996dbf](https://github.com/canonical/hydra-operator/commit/9996dbf72888a938d9eced7b512009122a9057c7))
* **deps:** update dependency lightkube to v1 ([#600](https://github.com/canonical/hydra-operator/issues/600)) ([e629051](https://github.com/canonical/hydra-operator/commit/e6290510196cce30d6d2d3e35de60c336edd90d6))
* **deps:** update dependency lightkube-models to ~=1.36.3.8 ([3eda8a1](https://github.com/canonical/hydra-operator/commit/3eda8a12b6c4952e6aea30b851d18385373317ed))
* **deps:** update dependency lightkube-models to ~=1.36.3.8 ([#588](https://github.com/canonical/hydra-operator/issues/588)) ([6930e47](https://github.com/canonical/hydra-operator/commit/6930e470f5ae6882794425ad2c3f56edc8ac1a6f))
* **deps:** update dependency ops to v3.8.1 ([d9bdb86](https://github.com/canonical/hydra-operator/commit/d9bdb86aed84057a1f5b6d2b0e59c7213b304c36))
* **deps:** update dependency ops to v3.8.1 ([#592](https://github.com/canonical/hydra-operator/issues/592)) ([1f1bc83](https://github.com/canonical/hydra-operator/commit/1f1bc8328debe2be7a19b8e9986ce4a0352c495a))
* **oauth:** reconcile oauth clients holistically ([ce2f762](https://github.com/canonical/hydra-operator/commit/ce2f762dc5f7ce67d9d1a414a9e7df48af98f387)), closes [#560](https://github.com/canonical/hydra-operator/issues/560) [#591](https://github.com/canonical/hydra-operator/issues/591)
* **oauth:** reconcile oauth clients holistically instead of deferring ([#604](https://github.com/canonical/hydra-operator/issues/604)) ([d6eaad2](https://github.com/canonical/hydra-operator/commit/d6eaad2eba0b019ca9b4929441f93559cee3603e))

## [3.1.1](https://github.com/canonical/hydra-operator/compare/v3.1.0...v3.1.1) (2026-07-09)


### Bug Fixes

* update canonical/identity-team action to v1.14.2 ([cdec100](https://github.com/canonical/hydra-operator/commit/cdec1009b03d59b7d3e2b7615d2751ef8cdbd2bd))

## [3.1.0](https://github.com/canonical/hydra-operator/compare/v3.0.2...v3.1.0) (2026-07-06)


### Features

* add arm64 support ([#573](https://github.com/canonical/hydra-operator/issues/573)) ([982e565](https://github.com/canonical/hydra-operator/commit/982e565875d4b481063c8875244b51d5d32f3ca6))
* add flag to prefer in-cluster URLs to cross-cluster when internal-route is enabled ([a866a5e](https://github.com/canonical/hydra-operator/commit/a866a5e055d23150845aa6b6304e3906b7ef4d49))
* support arm64 ([9d06d3e](https://github.com/canonical/hydra-operator/commit/9d06d3e01a6a1b436e3afeb3595550c02729dfb3))


### Bug Fixes

* make redirect_uri optional ([0ac595a](https://github.com/canonical/hydra-operator/commit/0ac595a176594815b8a356d3d83b483da7b1d80d))
* update charm dependent libs ([adb0c8e](https://github.com/canonical/hydra-operator/commit/adb0c8e3432ef682b47234bb187afa61bced0936))

## [3.0.2](https://github.com/canonical/hydra-operator/compare/v3.0.1...v3.0.2) (2026-04-25)


### Bug Fixes

* add claims field to webhook lib ([3315320](https://github.com/canonical/hydra-operator/commit/33153204f827d9b41b07e2cb1b26a18b0988a762))
* update charm dependent libs ([ef182ce](https://github.com/canonical/hydra-operator/commit/ef182ce59b7edb41f937851303902de5fbef31f5))

## [3.0.1](https://github.com/canonical/hydra-operator/compare/v3.0.0...v3.0.1) (2026-01-29)


### Bug Fixes

* Adjust terraform module to remove offer ([#498](https://github.com/canonical/hydra-operator/issues/498)) ([dde067f](https://github.com/canonical/hydra-operator/commit/dde067f71e7d895d55639d22e882cceb40dbec78))

## [3.0.0](https://github.com/canonical/hydra-operator/compare/v2.0.0...v3.0.0) (2026-01-27)


### ⚠ BREAKING CHANGES

* key-values with quotes & commas in metadata

### Features

* add allowed_top_level_claims for groups when token hook is enabled ([219de0d](https://github.com/canonical/hydra-operator/commit/219de0d69d2a5ead74d528ac73249c2626f068f7))
* expose .well-known/oauth-authorization-server endpoint ([17213f9](https://github.com/canonical/hydra-operator/commit/17213f972671c56781a08eda889fd208a5285849))
* key-values with quotes & commas in metadata ([5272727](https://github.com/canonical/hydra-operator/commit/52727270bd9a5c6ce49d1e10889931b706ca460a))
* key-values with quotes & commas in metadata ([#453](https://github.com/canonical/hydra-operator/issues/453)) ([053c4de](https://github.com/canonical/hydra-operator/commit/053c4de0f6d5309bf52dbfcf0b2cb550e0f770b6))
* promote groups claim to top-level in access tokens ([#489](https://github.com/canonical/hydra-operator/issues/489)) ([fd57e87](https://github.com/canonical/hydra-operator/commit/fd57e87b52bccee254ebeaf8d70a1da222ac32c6))


### Bug Fixes

* change emitted events base class ([fa741c6](https://github.com/canonical/hydra-operator/commit/fa741c656e3392876e89aab0a5adc709e7117a92))
* fix the migration docs ([88b311f](https://github.com/canonical/hydra-operator/commit/88b311fd6dbaba4baedc4f632763031c2a29fc82))
* fix the migration docs ([#473](https://github.com/canonical/hydra-operator/issues/473)) ([89326d9](https://github.com/canonical/hydra-operator/commit/89326d996046bc27266638186cad5aa4fe407d52))
* fix the run-migration action to check container connectivity ([1a82be1](https://github.com/canonical/hydra-operator/commit/1a82be19f8db237a763b789f4e4351e79b83d310))
* fix the run-migration action to check container connectivity ([#461](https://github.com/canonical/hydra-operator/issues/461)) ([0dbe050](https://github.com/canonical/hydra-operator/commit/0dbe0505547a2ef0cba89f4ad5b6160cbd67b1af))
* fix the usages of WorkloadService.is_running ([65ece4d](https://github.com/canonical/hydra-operator/commit/65ece4d359053b07e929e6c43ff3105f271e9c05))
* fix the usages of WorkloadService.is_running ([#465](https://github.com/canonical/hydra-operator/issues/465)) ([abd1931](https://github.com/canonical/hydra-operator/commit/abd19317041310a4b25e2a55a2a1ddc654414782))
* update device config ([77a2b1b](https://github.com/canonical/hydra-operator/commit/77a2b1b7d2008680100fa0e6f20c90c0980b6df0))

## [2.0.0](https://github.com/canonical/hydra-operator/compare/v1.2.0...v2.0.0) (2025-11-17)


### ⚠ BREAKING CHANGES

* drop public and admin ingresses, rewrite internal ingress to internal route

### Features

* introduce public-route relation ([1c1f1bc](https://github.com/canonical/hydra-operator/commit/1c1f1bc8b06857b2ba12bc5ce0baa63cfc6cf060))
* List all details except secrets in `list-oauth-clients` output ([e5fbd2a](https://github.com/canonical/hydra-operator/commit/e5fbd2a5127a844038657b6a53d04757709d0d28))
* List all details except secrets in `list-oauth-clients` output ([3b10539](https://github.com/canonical/hydra-operator/commit/3b105392f0338c044a34ac547c64eb75575e15c9))
* update juju_application resource name ([70a330f](https://github.com/canonical/hydra-operator/commit/70a330f6b877830bf1b993c80862e98dfb243f5b))


### Bug Fixes

* add collect_status handler ([e76ba94](https://github.com/canonical/hydra-operator/commit/e76ba94956625ff15d8a6168d75b6cd87dfdbe9a))
* add config to prepopulate the hydra keys ([3a9a459](https://github.com/canonical/hydra-operator/commit/3a9a45976e2a8f15c712292a0a4814f881e265f8))
* add health check handlers ([ce8c745](https://github.com/canonical/hydra-operator/commit/ce8c7454d38821e4c456573c9c2df7188099f3c6))
* add secret management actions ([0449395](https://github.com/canonical/hydra-operator/commit/0449395efd3b7f44a3e630f0c44e8c68fb800ad5))
* drop public and admin ingresses, rewrite internal ingress to internal route ([d2b56d5](https://github.com/canonical/hydra-operator/commit/d2b56d52e0508b17100445797ec93e1a0268aa29))
* improve route integration handling logic ([28392b5](https://github.com/canonical/hydra-operator/commit/28392b5778bf380f911eadc66ffbdc7452489ef1))
* remove the storedstate to fix the missing config file issue when pod gets recreated ([2c492ce](https://github.com/canonical/hydra-operator/commit/2c492ceb9020ab9642037f411988602d2b549496))
* remove the storedstate to fix the missing config file issue when the pod gets recreated ([ba710b8](https://github.com/canonical/hydra-operator/commit/ba710b85751466055eb6012a7bde276dfc977364))
* stop service when database is gone ([8d3f400](https://github.com/canonical/hydra-operator/commit/8d3f400238857d79e6eb7d3221cf9c845a7a1738))
* switch to use -route relations in the tf module ([5856b84](https://github.com/canonical/hydra-operator/commit/5856b846f28df58a4a8d7153940629ab872ab1dc))
* update charm dependent libs ([81df22f](https://github.com/canonical/hydra-operator/commit/81df22f80796e26fa7cc292b78fe47fbaee6792a))
* upgrade tf module to use 1.0.0 syntax ([9e1acf2](https://github.com/canonical/hydra-operator/commit/9e1acf26770d3f29fb865f702c0dc06c5da7c9f9))
* use owner and name for model ds ([7c3a403](https://github.com/canonical/hydra-operator/commit/7c3a4036cbfa552242576ccd00a022aa84c24764))
* use proper integration name for internal route ([68168de](https://github.com/canonical/hydra-operator/commit/68168de505c97fe9049b6a8bba3b2d7dda7cc78f))
* use terraform module in deployment ([31ed04a](https://github.com/canonical/hydra-operator/commit/31ed04a0059b5c4862f3ce233daa2b999456e502))

## [1.2.0](https://github.com/canonical/hydra-operator/compare/v1.1.8...v1.2.0) (2025-07-09)


### Features

* add name to the create and update actions ([38f3b33](https://github.com/canonical/hydra-operator/commit/38f3b333b4f90a6209342308220e7451078ec636))
* expose client-uri via cli ([09e92b1](https://github.com/canonical/hydra-operator/commit/09e92b1e3ce5c4bd54c68fde06a421ec215f7475))
* expose contacts via cli ([8f007cc](https://github.com/canonical/hydra-operator/commit/8f007cc78d1a616590eeb28dd35798270ebdd504))


### Bug Fixes

* add serializer for metadata ([f10cf75](https://github.com/canonical/hydra-operator/commit/f10cf758b62ab5914cfb82e51349f5bb58c730d1))

## [1.1.8](https://github.com/canonical/hydra-operator/compare/v1.1.7...v1.1.8) (2025-07-08)


### Bug Fixes

* do not always set maintenance status ([de9678c](https://github.com/canonical/hydra-operator/commit/de9678c84b7c796340eb1be39ab96a79f030e061))
* don't restart service if config didn't change ([3d7f6b3](https://github.com/canonical/hydra-operator/commit/3d7f6b3de94a1473523e3f62ac4a110b1668dda1))
* use storedstate to check if config changed ([1e8d58e](https://github.com/canonical/hydra-operator/commit/1e8d58e779be990025d1034b7247e6f5f8ddab13))

## [1.1.7](https://github.com/canonical/hydra-operator/compare/v1.1.6...v1.1.7) (2025-07-04)


### Bug Fixes

* use proper charm name ([7044ff3](https://github.com/canonical/hydra-operator/commit/7044ff3dd6e23a4034fab806b11691c5b098d7b3))

## [1.1.6](https://github.com/canonical/hydra-operator/compare/v1.1.5...v1.1.6) (2025-07-02)


### Bug Fixes

* update to juju 0.20 and switch to use endpoints ([7bf6da8](https://github.com/canonical/hydra-operator/commit/7bf6da837b46486ebec50b25457ae69b1a253a23))
* update to use juju 0.20 ([107cb5b](https://github.com/canonical/hydra-operator/commit/107cb5bed828617b88d7783c9637eaf6e31c1764))

## [1.1.5](https://github.com/canonical/hydra-operator/compare/v1.1.4...v1.1.5) (2025-06-30)


### Bug Fixes

* add token hook integration ([8807ab4](https://github.com/canonical/hydra-operator/commit/8807ab42313781fe72d5e5e4ab602ed06e209a3c))
* block the charm when public ingress is not secured in non-dev mode ([d2df5c1](https://github.com/canonical/hydra-operator/commit/d2df5c1ec0dd358caa05238d0fb948c1f975a0ba))
* fix tests ([db5c0ff](https://github.com/canonical/hydra-operator/commit/db5c0ff0ca6db95789890f9a7dd51479fd8fb8a3))
* fix the issue that disregards the dev mode when dev config is set to true ([4a0ee32](https://github.com/canonical/hydra-operator/commit/4a0ee32026212bc229539dcc49e64455f59ce2d1))
* mark ui relation as mandatory ([b3b82bd](https://github.com/canonical/hydra-operator/commit/b3b82bd0d9c3bbca87294b60b864a06b2e1b81a8))

## [1.1.4](https://github.com/canonical/hydra-operator/compare/v1.1.3...v1.1.4) (2025-05-09)


### Bug Fixes

* fix constraint ([6a74fed](https://github.com/canonical/hydra-operator/commit/6a74fed3fb49e791d0270d762502d8f9c31267f6))

## [1.1.3](https://github.com/canonical/hydra-operator/compare/v1.1.2...v1.1.3) (2025-05-09)


### Bug Fixes

* add pod constraints ([f0b011c](https://github.com/canonical/hydra-operator/commit/f0b011c9243774a4c2baf9805e7fe0a727fd85a7))
* block charm if not integrated with ui ([f3726e4](https://github.com/canonical/hydra-operator/commit/f3726e44b4a47cb32bb8c09eb3b0f85d10ebe7d3))
* wait for login ui integration to be ready ([763c825](https://github.com/canonical/hydra-operator/commit/763c8254875d722731bb0d99e091d67b5ce3ac5b))

## [1.1.2](https://github.com/canonical/hydra-operator/compare/v1.1.1...v1.1.2) (2025-05-02)


### Bug Fixes

* fix tests ([0d6456f](https://github.com/canonical/hydra-operator/commit/0d6456f27a60eb36cdeb8c5d5674042917d0a6de))
* update charm dependent libs ([dd8d12f](https://github.com/canonical/hydra-operator/commit/dd8d12f6a647ad7faf6e9f7565e4f7b99b90f9e3))
* update charm libs ([85f17a0](https://github.com/canonical/hydra-operator/commit/85f17a0a93a1b80679e6afbfa23fe983999916b9))

## [1.1.1](https://github.com/canonical/hydra-operator/compare/v1.1.0...v1.1.1) (2025-04-01)


### Bug Fixes

* address CVEs ([6075941](https://github.com/canonical/hydra-operator/commit/6075941d6581ae42b9251ef44bf1097fc36960b7)), closes [#297](https://github.com/canonical/hydra-operator/issues/297)

## [1.1.0](https://github.com/canonical/hydra-operator/compare/v1.0.0...v1.1.0) (2025-03-24)


### Features

* add terraform module ([531ded2](https://github.com/canonical/hydra-operator/commit/531ded2679ca38bc3c18755feb21beb6d0003e59))
* add the terraform module for the charm ([d69a806](https://github.com/canonical/hydra-operator/commit/d69a80662ae069732c3198b06d91b8cd037d94af))


### Bug Fixes

* add reconcile-oauth-clients action ([0789efc](https://github.com/canonical/hydra-operator/commit/0789efc545516732c62c5ae4ae5f8ae685ba78b1))
* do not remove client on relation_broken ([4f16be0](https://github.com/canonical/hydra-operator/commit/4f16be0e45e61adcae5268b93a3473360aee468f)), closes [#268](https://github.com/canonical/hydra-operator/issues/268)
* fix the lint ([e0e34a9](https://github.com/canonical/hydra-operator/commit/e0e34a964565d1ee6441e50e457eed5d613c0b1b))
* fix the lint ci and traefik charm in integration test ([7f21c54](https://github.com/canonical/hydra-operator/commit/7f21c54e1c08e629ad438bec6a685f345c8b8c0b))
* provide optional flag in charmcraft.yaml ([358e91f](https://github.com/canonical/hydra-operator/commit/358e91f7cab8f8a033e217662d1abe0408854e08))

## 1.0.0 (2025-03-07)


### Features

* added alert rules to hydra ([58462ac](https://github.com/canonical/hydra-operator/commit/58462ac00457d10789ee834f4bb32edcd3aa618b))
* added automerge and auto-approve to charm lib updates ([53e4f18](https://github.com/canonical/hydra-operator/commit/53e4f18e83d5b98bfaff009ab4105b0545889606))
* added base-channel parameter to release-charm action ([d9c7e0a](https://github.com/canonical/hydra-operator/commit/d9c7e0afa7e0d9bd311bef019cf77bb5ecff5966))
* added grafana dashboard ([5fa646e](https://github.com/canonical/hydra-operator/commit/5fa646e5e4594dd257d7c62a12c3a0ae9646dd5d))
* added hydra side implementation of ui-endpoint-info interface ([#47](https://github.com/canonical/hydra-operator/issues/47)) ([d22b18e](https://github.com/canonical/hydra-operator/commit/d22b18e98d0a9a72a7af082a973a2ef9a4fb4980))
* added tracing integration to hydra operator ([0efe4d1](https://github.com/canonical/hydra-operator/commit/0efe4d1ec16a5b2c2ad26689176d0729c0bcf53e))
* added tracing unit test ([0efe4d1](https://github.com/canonical/hydra-operator/commit/0efe4d1ec16a5b2c2ad26689176d0729c0bcf53e))
* integrated with grafana-dashboard relation ([5fa646e](https://github.com/canonical/hydra-operator/commit/5fa646e5e4594dd257d7c62a12c3a0ae9646dd5d))
* introduce internal ingress ([92efe7a](https://github.com/canonical/hydra-operator/commit/92efe7ad001dda4b540f5422cea1a8516a4b2173))
* migrate to ingress v2 ([0987a59](https://github.com/canonical/hydra-operator/commit/0987a5978ebc36b1b1cf2d05339a449993007df8))
* updated hydra_endpoints relation name to hydra-endpoint-info ([2953db2](https://github.com/canonical/hydra-operator/commit/2953db263f8ac843f64281d01f413d7a71285220))
* updated login_ui_endpoints lib and associated unit test ([41b3c89](https://github.com/canonical/hydra-operator/commit/41b3c89685b6feb033709219a94cad4114bd868b))
* upgrade to v2 tracing ([45d5703](https://github.com/canonical/hydra-operator/commit/45d570380eb3d3f14031049443b0fb3766f840f0))
* use tracing v2 ([f2a0250](https://github.com/canonical/hydra-operator/commit/f2a0250d25fcc5d3c913e97e512555b9ed035703))


### Bug Fixes

* add back jsonschema wheel ([718f438](https://github.com/canonical/hydra-operator/commit/718f4380047d03acef2b5e7b979aea0be206a2d4))
* add config for device flow ([bfa65ee](https://github.com/canonical/hydra-operator/commit/bfa65ee5bab2e5551d449e0c121e1d3eb16cfc33))
* add config option for jwt at ([2bad3e0](https://github.com/canonical/hydra-operator/commit/2bad3e07b714e9697950c5531808c0fcaa8488fe))
* add device to allowed grants ([81a7924](https://github.com/canonical/hydra-operator/commit/81a7924e8398147c830319d94a5ac3ccd7ef3495))
* add jsonschema to PYDEPS ([fb8d92e](https://github.com/canonical/hydra-operator/commit/fb8d92e9a31b9e21bc45e851d396eb074747a32b))
* add jwt_access_token field to relation databag ([9b6f147](https://github.com/canonical/hydra-operator/commit/9b6f14705946e3fac1f1e89303967cd15fbf30fa))
* add name to prometheus scrape job ([870dc5e](https://github.com/canonical/hydra-operator/commit/870dc5e0f01e1e6c4177992a49b42e6995b54ff4))
* add ory logo ([ec6dbb2](https://github.com/canonical/hydra-operator/commit/ec6dbb250764639c55b00fa073facb131c55a50a))
* bumped microk8s version to 1.28-strict/stable in CI ([b8fa625](https://github.com/canonical/hydra-operator/commit/b8fa6254e61bd652090bf59856af643aa7b28f80))
* call super restore ([6851a72](https://github.com/canonical/hydra-operator/commit/6851a72b6f2b67a25735e3be7edbca3743b190d6))
* charmhub review fixes ([8309f0b](https://github.com/canonical/hydra-operator/commit/8309f0b1df4b1e76a61efb4a700f12dbd7039cf7))
* check if traefik is ready instead of checking if relation is created ([3ecfc52](https://github.com/canonical/hydra-operator/commit/3ecfc522b48fa2890abeb3d32c4c780adc7abb65))
* check sanity of args from db relation ([31210c0](https://github.com/canonical/hydra-operator/commit/31210c05aeac0512d359278cb892fad0564109e8))
* deal with db endpoints list ([9985eef](https://github.com/canonical/hydra-operator/commit/9985eefbbb164f2ea7f2bc56274b35b818e9e81b))
* drop jsonschema binary from charm build ([76e49ce](https://github.com/canonical/hydra-operator/commit/76e49ceca2c23936cb98a2d498ecf7624c302242))
* drop version check ([c8bd031](https://github.com/canonical/hydra-operator/commit/c8bd031488d3ed10b4ba1451b784be0bda4fbbd5))
* enable device flow for oauth lib ([aae9203](https://github.com/canonical/hydra-operator/commit/aae92039128175fcae3ddfd0e7ab3193f543e70d))
* expose app version to juju ([363e685](https://github.com/canonical/hydra-operator/commit/363e685feff3dac37aead000f0f05cceb3e47a62)), closes [#133](https://github.com/canonical/hydra-operator/issues/133)
* fix the internal ingress configuration ([a90baab](https://github.com/canonical/hydra-operator/commit/a90baaba04001b76a63b060985199b84224ab54a))
* fixed dashboard ([6f5332a](https://github.com/canonical/hydra-operator/commit/6f5332a62deec87b3c648e5127f43b6a3a025473))
* fixed dashboard description ([a558e19](https://github.com/canonical/hydra-operator/commit/a558e1937d952ab10c0fbcae85f0a1d853ddc54e))
* fixed grafana dashboard ([19dcee5](https://github.com/canonical/hydra-operator/commit/19dcee5f93014e4bdfdce40744817ee2fd7d4256))
* fixed issue with log file directory ([#75](https://github.com/canonical/hydra-operator/issues/75)) ([6312120](https://github.com/canonical/hydra-operator/commit/6312120308d15835e2cde6ad10b1a04bddf07af8))
* fixed issue with ui_login_relations ([a62c751](https://github.com/canonical/hydra-operator/commit/a62c7513dcbfafb1e990da6953fa714c0c1efc8b))
* fixed log alerts ([a8ccce1](https://github.com/canonical/hydra-operator/commit/a8ccce17b141f0f9fa047dc365a48d6682833049))
* fixed log queries in dashboard ([c8261d3](https://github.com/canonical/hydra-operator/commit/c8261d3beac673ce761d975d70d6e68fed591f62))
* fixed loki alert rule ([1c883f5](https://github.com/canonical/hydra-operator/commit/1c883f59b1af1cfef4eecaa28c74c80c7f1dbef4))
* fixed loki alert rule ([f4a39bf](https://github.com/canonical/hydra-operator/commit/f4a39bf584554942f328ea5d7009fa1761e1db01))
* go to WaitingStatus if ingress not ready ([2ef7bbc](https://github.com/canonical/hydra-operator/commit/2ef7bbc6de10ede855418d2e6204c9e78f64aedf)), closes [#145](https://github.com/canonical/hydra-operator/issues/145)
* handle database relation departed ([1c7305b](https://github.com/canonical/hydra-operator/commit/1c7305b746813a386b899de42e745e194b195946)), closes [#137](https://github.com/canonical/hydra-operator/issues/137)
* handle event being emitted multiple times ([e5b9bcf](https://github.com/canonical/hydra-operator/commit/e5b9bcf8ff538cf7a0d62eab76036121811f41f0))
* **loki-rule:** improve error handling in json parsing ([fc41e1c](https://github.com/canonical/hydra-operator/commit/fc41e1cfd26aebeb33792100dc866689b1093490))
* **loki-rule:** improve error handling in json parsing ([648d656](https://github.com/canonical/hydra-operator/commit/648d65693f9fd6ec52408008eaf7d457ca58f960))
* make "dev" flag configurable ([f9a0fd8](https://github.com/canonical/hydra-operator/commit/f9a0fd86914c84f4c06f56d57e194451e9a8ca6b)), closes [#130](https://github.com/canonical/hydra-operator/issues/130)
* make ingress relation mandatory ([80f3a3b](https://github.com/canonical/hydra-operator/commit/80f3a3bf71008df91eb7d58181492be65b6fc2ae))
* minor fixes in unit tests ([7f4acd5](https://github.com/canonical/hydra-operator/commit/7f4acd5bde764039cc7e810f5adf878188e76317))
* move to loki v1 for log forwarder ([64ebad4](https://github.com/canonical/hydra-operator/commit/64ebad48b75498ef06c6bf4bf5def62fab4b3b3c))
* move to use log forwarder across the board ([b2d7d25](https://github.com/canonical/hydra-operator/commit/b2d7d2574c4cbc5e03a15468207735c12ab577fb))
* patch if secret not found ([bba98a6](https://github.com/canonical/hydra-operator/commit/bba98a6c330316b7b44020fd9dd1f18788eae535))
* pined pytest-asyncio to version 0.21.1 ([0f3b8d0](https://github.com/canonical/hydra-operator/commit/0f3b8d0d93b8bcb71cd8b9ad2063a23cabeed632))
* rebased auto-approver.yaml ([86d7e0e](https://github.com/canonical/hydra-operator/commit/86d7e0e0bd4795f7dc01a196c6d91aea088cf756))
* refactored _hydra_layer property ([83361ae](https://github.com/canonical/hydra-operator/commit/83361aeaf67fccdaa8a18c96c34df4ef42550608))
* remove renovate workflow ([2290283](https://github.com/canonical/hydra-operator/commit/22902831be9fbda771da3faba9f9b2086d86607b))
* renamed release-approver to auto-approver ([cbb6e36](https://github.com/canonical/hydra-operator/commit/cbb6e3651d6c7585e8df8f9b2d425d91bb1fce3c))
* shorten hydra is_created and is_running methods ([3b4d8c7](https://github.com/canonical/hydra-operator/commit/3b4d8c7f5d580117f610ed38ca2247a5cf9dbf2f))
* status on migration action ([9daff4b](https://github.com/canonical/hydra-operator/commit/9daff4b6c43fc7e0e639c97f696944276d7391da))
* switch to use relation_broken on oauth_provider ([6b3d129](https://github.com/canonical/hydra-operator/commit/6b3d129f621ca281cbe85dd364b9453ddb8260cb))
* typo on is_running() ([24161f9](https://github.com/canonical/hydra-operator/commit/24161f9c965aca0178046f3c6b9cd725649486dd))
* update alert rules ([212393c](https://github.com/canonical/hydra-operator/commit/212393c2e34bcbe253a78cb0b09a2fce2108a8ef))
* update grafana dashboards ([01a2e6f](https://github.com/canonical/hydra-operator/commit/01a2e6f7d31fd1aeb225c80344a8b20ab3726729))
* update run-migration action ([3fe4232](https://github.com/canonical/hydra-operator/commit/3fe423209dc29836960197387fc29e81067e3473))
* update status message ([7f1187a](https://github.com/canonical/hydra-operator/commit/7f1187add832abe883601cbeeba677744ea65dd5))
* updated charm according to future change in tempo-k8s charm lib ([a0547f6](https://github.com/canonical/hydra-operator/commit/a0547f6fad4191747ad8180fa53d0d275b76a88b))
* updated charm.py according to changes in login_ui_endpoints relation ([c9f3f9a](https://github.com/canonical/hydra-operator/commit/c9f3f9aec83673f3ff80ec7eb6b4c8910804a926))
* updated checkout to v4 ([cbb6e36](https://github.com/canonical/hydra-operator/commit/cbb6e3651d6c7585e8df8f9b2d425d91bb1fce3c))
* updated login_ui_endpoints relation ([6c1dc16](https://github.com/canonical/hydra-operator/commit/6c1dc16bc7879cc67fd5d302ae1141a41fe638a0))
* updated to latest tempo lib ([7f4acd5](https://github.com/canonical/hydra-operator/commit/7f4acd5bde764039cc7e810f5adf878188e76317))
* use `oidc_error_url` ([90efa62](https://github.com/canonical/hydra-operator/commit/90efa62e02db63bc23fecf7cdcf8ba900e6fb4d2))
* use dataclasses.fields ([4a3b7d2](https://github.com/canonical/hydra-operator/commit/4a3b7d25f7558dbf926b05153a5e02b9deefcbfb))
* use DSN env var to run migration ([e004cf1](https://github.com/canonical/hydra-operator/commit/e004cf17435b8aef51be8fb23792f9be5a7c8cab))
* use http endpoint in endpoint-info integration ([061e5e9](https://github.com/canonical/hydra-operator/commit/061e5e97749c74e4f549461c44b451bc9566ef1d))
* use http endpoint in endpoint-info integration ([19c10d1](https://github.com/canonical/hydra-operator/commit/19c10d14e0c3ad45092e56d67362c1e764112012))
* use internal ingress if set, otherwise stick with k8s networking ([03bc551](https://github.com/canonical/hydra-operator/commit/03bc551e72fbe8f360c2c1a58f650d5d71990409))
* use oidc_error_url in config ([fafa239](https://github.com/canonical/hydra-operator/commit/fafa239d26ce0da057340e0aeae717d1e60f6499))
* use optional typing on get_provider_info ([996e8f2](https://github.com/canonical/hydra-operator/commit/996e8f253e896dbcbee3f3e0340bcb1cd75c4c03))
