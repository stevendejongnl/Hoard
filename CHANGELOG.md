## [1.83.1](https://github.com/stevendejongnl/Hoard/compare/v1.83.0...v1.83.1) (2026-12-16)

### Code Refactoring

* **bootstrap:** exempt only the service builder from the singleton rules ([adfb7f7](https://github.com/stevendejongnl/Hoard/commit/adfb7f733b4af13d9e36d6d150dc4811a8762631))
* **bootstrap:** move the settings, the composition root, the app factory, the lifespan and the static site into app/bootstrap ([ec0809a](https://github.com/stevendejongnl/Hoard/commit/ec0809ad5989778676ce595f2e32014ac5a871db))
* **control:** move the temperature history into the control context and remove dead code ([3591aec](https://github.com/stevendejongnl/Hoard/commit/3591aec7d81f8133d3a5ae679e9bda10b7a074c1))
* **control:** put the log download, the web clients and the power step of a print behind the printer console ([752f777](https://github.com/stevendejongnl/Hoard/commit/752f7771094612cedda7b58040da1c509fa63845))
* **db:** name the schema step of the detection tables after what it creates ([1ea24ba](https://github.com/stevendejongnl/Hoard/commit/1ea24ba879da12205ddd575f4c52754550580bdf))
* **health:** drop the exports of the health contracts that nothing imports ([8c1594c](https://github.com/stevendejongnl/Hoard/commit/8c1594c246abd9f6faa7d26e2def5e83a48a0663))
* **health:** move the fault and hidden row tables and queries into the health infrastructure ([cf4347c](https://github.com/stevendejongnl/Hoard/commit/cf4347c2aa79788ea4facd80e17b945c7cfa1153))
* **health:** move the host object rule, fault detectors and section builders into the health domain ([b7a196d](https://github.com/stevendejongnl/Hoard/commit/b7a196d0d825b5520d8aebd25cfac095b99bd357))
* **health:** move the host reader, system overview, fault watcher and Pi stats poller into the health application layer ([13d7550](https://github.com/stevendejongnl/Hoard/commit/13d75506155ee3f90cdfb2e25674d8083071bd77))
* **health:** move the system routes into the health interface and build the background loops in the composition ([cdaa2ef](https://github.com/stevendejongnl/Hoard/commit/cdaa2eff38c8cddfe3e39cc286253b83d16800a8))
* **platform:** add the package files of the platform and of its Moonraker client ([25b12c7](https://github.com/stevendejongnl/Hoard/commit/25b12c7c94065b84bd3b7cfc4e3966ba86f3b336))
* **platform:** move the Moonraker client and its circuit breaker to app/platform/moonraker ([087d180](https://github.com/stevendejongnl/Hoard/commit/087d1802bdf7d20255ca81f4ef058a6661f61e13))
* **printing:** keep the log text of a photo that cannot be removed for a bad job id ([710452b](https://github.com/stevendejongnl/Hoard/commit/710452bfa3ada34c8a86bba01d057c7330833937))
* **printing:** move the file library of the printer into the printing context ([a2e2f90](https://github.com/stevendejongnl/Hoard/commit/a2e2f90427f50774e340e32d9b85e78847476cf6))
* **printing:** move the live printer state into the printing context ([cb1170a](https://github.com/stevendejongnl/Hoard/commit/cb1170a1dbb304d73b757474a0c85891af29ede0))
* **printing:** move the print history and detail routes into the printing context ([05189eb](https://github.com/stevendejongnl/Hoard/commit/05189eb3b5e312c3f66ba9dd9f656cc935ec5965))
* **printing:** move the print jobs and photos behind ports of the printing context ([b25b761](https://github.com/stevendejongnl/Hoard/commit/b25b761f5d4f5c58787d046bac8dbea642494458))
* **printing:** split the print recorder into use cases of the printing context ([7957bb7](https://github.com/stevendejongnl/Hoard/commit/7957bb7a42f5f15252de44b76cfb5289e8449936))
* **shared:** keep the ports and the busy print states of several contexts in a shared kernel ([6de2f7e](https://github.com/stevendejongnl/Hoard/commit/6de2f7ea1f07e91c37ab7c2b7d57f15174829627))

### Documentation

* **bootstrap:** the README layout names app/bootstrap and app/shared ([2afe464](https://github.com/stevendejongnl/Hoard/commit/2afe46466fe4485f8115b4c68dfb53394973958e))
* **readme:** the layout names the platform, health and printing folders ([7750b57](https://github.com/stevendejongnl/Hoard/commit/7750b5714d85936b4f9421ead27deaa2e32668cc))

## [1.83.0](https://github.com/stevendejongnl/Hoard/compare/v1.82.2...v1.83.0) (2026-12-16)

### Features

* **print-ready:** the spool select shows a color dot, the name, the grams left and a hint ([ecf0258](https://github.com/stevendejongnl/Hoard/commit/ecf0258c5ecd91127df7d14b22c9d4bfaf156e5a))

### Code Refactoring

* **control:** the control rules, the status description and the layout rules move into a pure domain, the access into the application, and the control routes and request models into the interface of the context ([fa680a3](https://github.com/stevendejongnl/Hoard/commit/fa680a353327b4113645302d781048b462d39443))
* **control:** the layout table and queries move out of the database module into the infrastructure of the context behind a repository port ([c73d137](https://github.com/stevendejongnl/Hoard/commit/c73d13729e8407b568c8373877c243685d304e95))
* **control:** the printer console holds the use cases of the Control page behind a line to the printer, and the routes only parse, call it and map its errors ([aa88cd9](https://github.com/stevendejongnl/Hoard/commit/aa88cd9db5815585358e9309d43e790d2fbbd7e6))
* **projects:** the project service holds the file, cover, cost and cache work and the routes only parse, call it and map its errors ([a94a4cc](https://github.com/stevendejongnl/Hoard/commit/a94a4ccf61f8e432f8b334959c5273c57cad79ea))

### Documentation

* **readme:** the layout names the control context ([effa241](https://github.com/stevendejongnl/Hoard/commit/effa24113b581a558f09849509b57536a330c68b))

## [1.82.2](https://github.com/stevendejongnl/Hoard/compare/v1.82.1...v1.82.2) (2026-12-16)

### Code Refactoring

* **power:** the power poller and the hub switch reader move into the application of the power context and leave through its contracts ([115af00](https://github.com/stevendejongnl/Hoard/commit/115af00b83289325dc737114879300f48cad708a))
* **projects:** the project routes, their schemas and the link enrichment move into the interface, application and infrastructure of the context ([6a37020](https://github.com/stevendejongnl/Hoard/commit/6a37020e952cb9c20f9f49992538b79b38de5cac))
* **projects:** the project tables and queries move out of the database module into the infrastructure of the context behind a repository port ([d56f179](https://github.com/stevendejongnl/Hoard/commit/d56f17962cb5541cd5e13febeca2a562f3202df1))
* **projects:** the update rule, the file and cover rules, the reading of links and the cost of a print move into the pure domain of the projects context ([2e6fc94](https://github.com/stevendejongnl/Hoard/commit/2e6fc9481dcdb350e5d623ee7d096b186d6fc06a))

## [1.82.1](https://github.com/stevendejongnl/Hoard/compare/v1.82.0...v1.82.1) (2026-12-16)

### Code Refactoring

* **power:** the auto power-off settings table and queries move into the infrastructure of the context, behind a store port and a settings service ([4ee4310](https://github.com/stevendejongnl/Hoard/commit/4ee4310866194cdd054d76cf1e22f4efc243db10))
* **power:** the power routes, their schemas and the switch routes live in the interface of the context, and the rest of the app uses its contracts and composition ([6548c2d](https://github.com/stevendejongnl/Hoard/commit/6548c2d0decb573dd0d43dd4f07d4164aded0c54))
* **power:** the switch rules, the auto power-off rules and the power sequence rules move into the power domain, and their use cases into its application ([640d48f](https://github.com/stevendejongnl/Hoard/commit/640d48fafc1ba270b79e0da0a63e9e9b4c230f55))
* **spools:** the routes and the recorder get the spools through their contracts, and the spool schema is a step of the context ([4efd4fb](https://github.com/stevendejongnl/Hoard/commit/4efd4fb8545b883618d6a8063b31b5b924a55a0e))

### Documentation

* **readme:** the layout names the spools and power contexts ([c96d070](https://github.com/stevendejongnl/Hoard/commit/c96d0708eb19db7a384857fea71a76f555c6a7ab))

## [1.82.0](https://github.com/stevendejongnl/Hoard/compare/v1.81.1...v1.82.0) (2026-12-16)

### Features

* **db:** one long-lived connection with a lock around each unit of work, closed when the app stops and in the test fixtures ([543295a](https://github.com/stevendejongnl/Hoard/commit/543295a180c4394d6a71dbfe60d02626eedca909))
* **power:** the idle time has Field limits and a bad stored value shows the defaults ([be3f93b](https://github.com/stevendejongnl/Hoard/commit/be3f93bec5eb1e1ae3443fe6626b5f146cad4727))
* **routes:** a failed printer request has a fixed text and one documented error shape, and the print routes name their response models ([0e1b389](https://github.com/stevendejongnl/Hoard/commit/0e1b3895d1332f4bc596172265d8d5e981b4d7b0))
* **search:** the answer says when the history is unavailable, spools and projects are searched in the database ([65d0618](https://github.com/stevendejongnl/Hoard/commit/65d0618daa8775b87e486df85298a38bb2353e31))
* **spools:** the update rule and the spool use cases live in the domain and the application, behind ports ([571c09c](https://github.com/stevendejongnl/Hoard/commit/571c09c9f40504fdb6eb6d91b082cc9c5971b43f))

### Bug Fixes

* **tests:** the shared app and the power setup tests use isolated settings, not the env file ([138b754](https://github.com/stevendejongnl/Hoard/commit/138b754ede772501fd6f16f4815abe11d4dccfb3))

### Code Refactoring

* **spools:** the filament weight rules and the duplicate tag error move into the spools domain, with the contracts as the way in ([81d6241](https://github.com/stevendejongnl/Hoard/commit/81d62418cbaa18585922cd10b14e03f638ae1815))
* **spools:** the spool routes call the spool service from the interface layer of the context, and their tests move with them ([9b700c2](https://github.com/stevendejongnl/Hoard/commit/9b700c2eba3df5cad1a527f177cd0e61134dd923))
* **spools:** the spool tables and queries move out of the database module into the infrastructure of the context ([fe5516c](https://github.com/stevendejongnl/Hoard/commit/fe5516ce3170666435f81e6185a0782004027feb))

## [1.81.1](https://github.com/stevendejongnl/Hoard/compare/v1.81.0...v1.81.1) (2026-12-15)

### Performance Improvements

* **db:** the totals of every project file come from one query ([c624fd0](https://github.com/stevendejongnl/Hoard/commit/c624fd074c919e12cdf339e631f07a72fc394f3b))
* **detection:** the dataset reads labelled alerts only and is served from a file ([309d998](https://github.com/stevendejongnl/Hoard/commit/309d99880e01382fd55e13001c8fbccf5b1160f8))
* **recorder:** a completed print makes one metadata request ([42f19fb](https://github.com/stevendejongnl/Hoard/commit/42f19fb58b129cc44721cd3195215b8ff167371b))

### Code Refactoring

* **config:** the app factory builds the settings once and every module gets them injected ([8183a24](https://github.com/stevendejongnl/Hoard/commit/8183a2499fd3654057e08e04d42a708f920a237d))
* **control:** the control routes ask and command the printer through one gateway ([298553c](https://github.com/stevendejongnl/Hoard/commit/298553c7177b9f7b2d57259a2058802bf63c5e50))
* **db:** the settings tables and the insert-then-read pattern share helpers ([26a98ed](https://github.com/stevendejongnl/Hoard/commit/26a98ed59682f06261a0d0ba48a9c8233bee913b))
* **power:** one Home Assistant switch adapter serves the auto power-off and the power sequence ([c50d656](https://github.com/stevendejongnl/Hoard/commit/c50d656fa6d8808935999d5835f762e9978eecb9))
* **prints:** one filament module and one job read for the print detail ([5561a96](https://github.com/stevendejongnl/Hoard/commit/5561a96dfdbc2ac3f969d38b4a0a343758d93236))
* **services:** the control access is built in the composition root ([d82fe64](https://github.com/stevendejongnl/Hoard/commit/d82fe64d00f8bc0d8bb9aebe04fc043d77174004))
* **services:** the event hub is built in the composition root ([86150fa](https://github.com/stevendejongnl/Hoard/commit/86150fa475c5eff024b747ef7c7c62c815d46f62))
* **services:** the home assistant client is built in the composition root and holds the influx client ([1097f44](https://github.com/stevendejongnl/Hoard/commit/1097f440c4c4e11b97b0b5577ecce2ede1dd6e53))
* **services:** the influx client is built in the composition root ([45031dd](https://github.com/stevendejongnl/Hoard/commit/45031dd4ca23765854e2b2c9d6261a4dc2d833e7))
* **services:** the moonraker client, the printer power and the power sequence are built in the composition root ([131d126](https://github.com/stevendejongnl/Hoard/commit/131d12621ed8d0a22eadf617058083eeebf669f9))

### Documentation

* **readme:** the moonraker, influx and home assistant clients are built in the composition root ([55d3d89](https://github.com/stevendejongnl/Hoard/commit/55d3d8934c3d0aaccc196b12e5c271d9fedf24f8))
* **readme:** the settings are built in the app factory ([a5eb9e8](https://github.com/stevendejongnl/Hoard/commit/a5eb9e8f866d35b2a8060d5bcbb85ab6c4e90964))

## [1.81.0](https://github.com/stevendejongnl/Hoard/compare/v1.80.0...v1.81.0) (2026-12-15)

### Features

* **chunks:** accept .g files in the chunk route like the file browser does ([ff929f1](https://github.com/stevendejongnl/Hoard/commit/ff929f12421433b6ed4a3d2a24415455e7098267))

### Bug Fixes

* **detection:** quote the file name in the evaluation address and refuse a file that is not text ([cb11baa](https://github.com/stevendejongnl/Hoard/commit/cb11baa93144e49da35c5a2e7237f242b7fbbf43))
* **mcp:** a bad client setting refuses the request with a 503 and a log line ([ce871dd](https://github.com/stevendejongnl/Hoard/commit/ce871dde35464cc504e27b34afdde739ed040f77))
* **upload:** show the message of the server when an upload part fails ([44229c7](https://github.com/stevendejongnl/Hoard/commit/44229c7b168bf0e9adaef3adea334cc0b8e744cf))

### Code Refactoring

* **cache:** the cache is a class built in install_services, kept on the app state and handed out as an instance ([95a959a](https://github.com/stevendejongnl/Hoard/commit/95a959aa9d7468c9434f709d5369728f3c8d1cb5))
* **camera:** the frame sample takes the probe and the last-frame canvas as arguments ([8870da2](https://github.com/stevendejongnl/Hoard/commit/8870da26a5bae8e8324e57eb75fe2c8803bb7055))
* **db:** spool tags and project print stats move behind Database methods ([b47c76e](https://github.com/stevendejongnl/Hoard/commit/b47c76efa1e201e1e0b367e821fc0af48abbf931))
* **db:** the database is injected into the services, with no module singleton ([bb91c3f](https://github.com/stevendejongnl/Hoard/commit/bb91c3f51ad529734eb41506da8e7bec96dcbf36))
* **detection:** build only the detectors the chosen backend uses ([31522f4](https://github.com/stevendejongnl/Hoard/commit/31522f450840957c479ed9aaf12074dd59254a36))
* **detection:** the suggestion reads only the labelled scores and the dataset is built off the event loop ([0461b2a](https://github.com/stevendejongnl/Hoard/commit/0461b2a3d3e836eb63fd3f8b555299a38dd42026))
* **persistence:** detection verdicts go in groups and pruning deletes with a subquery ([c591b95](https://github.com/stevendejongnl/Hoard/commit/c591b95e7350db14f73418892d574dd419ab11ca))
* **recorder:** look up one spool by id and list the print-to-spool links through public database methods ([d934e72](https://github.com/stevendejongnl/Hoard/commit/d934e72183b4290154dec2649d2de5b04b7ea0f1))
* **routes:** routes name the database by its port, not by the SQLite class ([8cea283](https://github.com/stevendejongnl/Hoard/commit/8cea283d1bb5e9d03322e12ccb930f20ef527b71))
* **services:** build the thumbnail cache and the frame rates in the composition root ([1f25de7](https://github.com/stevendejongnl/Hoard/commit/1f25de7e28f97a2eec2ee3b002aa364ce2c07309))

### Documentation

* **readme:** the composition root and the injected services ([15a9b75](https://github.com/stevendejongnl/Hoard/commit/15a9b755fd49ecab964f1e2687b51c0820e01738))

## [1.80.0](https://github.com/stevendejongnl/Hoard/compare/v1.79.0...v1.80.0) (2026-12-15)

### Features

* **enrichment:** follow at most three redirects and read at most one megabyte ([78d375c](https://github.com/stevendejongnl/Hoard/commit/78d375cea91b976cc776dc1b7e45cb2d616f3551))
* **moonraker:** convert a client-chosen file name to a path inside its root ([4db1412](https://github.com/stevendejongnl/Hoard/commit/4db1412d6be19a29faf5063325ba040904160a59))
* **projects:** an empty or null value clears the notes ([990166a](https://github.com/stevendejongnl/Hoard/commit/990166aabd2c262ee7c0f863d3b3b6c894d61498))
* **upload:** configurable upload limit and part size, streamed assembly, and a reaper for abandoned uploads ([f33a669](https://github.com/stevendejongnl/Hoard/commit/f33a66956796601d01f93dfa91f9f5964c51e4c1))
* **upload:** send a file bigger than one part in parts, with progress on the upload button ([5da449a](https://github.com/stevendejongnl/Hoard/commit/5da449aed354268a6aaccd631ea6cd1c13b3bf24))

### Documentation

* **readme:** upload parts and limits, link preview limits, converted file names, empty notes ([2b0ed39](https://github.com/stevendejongnl/Hoard/commit/2b0ed398aa9a23c751e4fea15ee061a33216dcbf))
* **screenshots:** take every screenshot again from the sample data ([2ffb34b](https://github.com/stevendejongnl/Hoard/commit/2ffb34ba4fe3c8cf8069a64b6c5b0b94757e86bf))

## [1.79.0](https://github.com/stevendejongnl/Hoard/compare/v1.78.0...v1.79.0) (2026-12-15)

### Features

* **ports:** protocols for the printer client, database, cache and energy readings ([40145aa](https://github.com/stevendejongnl/Hoard/commit/40145aa9b84540fca94c4a36131f92ee7d876e37))

### Bug Fixes

* **detection:** pause the failed print before saving the alert ([87a95c0](https://github.com/stevendejongnl/Hoard/commit/87a95c0ecb109d10ab03bbc4779e46622db58b43))
* **frontend:** follow a switch requirement circle once ([045170c](https://github.com/stevendejongnl/Hoard/commit/045170c7fc5f5096d396449c9a6fa4c97d8e318d))
* **home-assistant:** interpolate the energy at the exact start and end of a print ([0852a65](https://github.com/stevendejongnl/Hoard/commit/0852a65a3e126e663612d35489d55ec9ee10180d))
* **system:** read only transport failures as an unreachable host and hide non-numeric readings ([2dc2427](https://github.com/stevendejongnl/Hoard/commit/2dc24275dd2f8f29b06c5620b70d00cb492b5714))

### Code Refactoring

* **app:** build the database in create_app and inject it through provide_database ([ca6e24d](https://github.com/stevendejongnl/Hoard/commit/ca6e24d9c168181576607095cc41489de240d303))
* **detection:** write the kept frame off the event loop ([1270ccf](https://github.com/stevendejongnl/Hoard/commit/1270ccfcc9bb6ef7b236d73c2804e34d1e394278))
* **routes:** public printer address and spool price recalculation, search skips broken jobs ([b495790](https://github.com/stevendejongnl/Hoard/commit/b49579096a71464ac29f4f8db3fd39495daec6a3))

## [1.78.0](https://github.com/stevendejongnl/Hoard/compare/v1.77.0...v1.78.0) (2026-12-15)

### Features

* **power:** the recovery after the power came on can be awaited ([8533af1](https://github.com/stevendejongnl/Hoard/commit/8533af1e8f1749433695b2953a1b5451711b8fd6))
* **push:** the vapid key route takes the notifier by injection ([42b7388](https://github.com/stevendejongnl/Hoard/commit/42b7388495e9a447c1c5e3a9685daead664c64d5))

### Bug Fixes

* **access:** show a failed answer also when no request is on screen ([c228e44](https://github.com/stevendejongnl/Hoard/commit/c228e4416a2001316fc32e5e42f07b2f464ac0cf))
* **access:** show the failed answer inside the request dialog ([39c9849](https://github.com/stevendejongnl/Hoard/commit/39c9849e238d9783d16ec2710b424fc2acf9ba54))
* **access:** show why an answer failed and keep the request when a refresh fails ([793eada](https://github.com/stevendejongnl/Hoard/commit/793eadab336381f25518e047072dbd990504d9ac))
* **api:** delete calls and the tag lookup fail with an HttpError and an empty answer is accepted ([52bcbf5](https://github.com/stevendejongnl/Hoard/commit/52bcbf51923b41e74389b9250b9459bff0d3170f))
* **app:** an unknown api, stream or mcp path is a 404 and not the site ([03358f8](https://github.com/stevendejongnl/Hoard/commit/03358f81bc6a82b8e894baba4a21ad6812db5f57))
* **app:** key the page on the route so detail pages reload ([e6d5f14](https://github.com/stevendejongnl/Hoard/commit/e6d5f14e5c1a3b4daed33a646db3a8af07dafd82))
* **auto-power-off:** a printer that does not answer holds the idle timer ([9214ee2](https://github.com/stevendejongnl/Hoard/commit/9214ee2037de100ede7adcafe9f9756be3b8c819))
* **background:** keep a reference to fire-and-forget tasks and log their failure ([9e9b6fa](https://github.com/stevendejongnl/Hoard/commit/9e9b6fae766c1f15ef8a3eb54f4ef83d7558aa2c))
* **cache:** close the client when the ping fails and escape glob characters in a prefix ([40d3aa4](https://github.com/stevendejongnl/Hoard/commit/40d3aa42ff805b887804ae196cc330de9c651bc7))
* **camera:** cancel the waiting retry, check the snapshot answer, close the picture, keep the camera index valid ([906b9a3](https://github.com/stevendejongnl/Hoard/commit/906b9a366c0f3b29856a860c3f389f0df41d7dd8))
* **cbor:** refuse a break in a known length, an odd map and an integer that is too large ([be5004c](https://github.com/stevendejongnl/Hoard/commit/be5004c534ec8ef34a78dd595b18bb6a60049c7b))
* **chunks:** lock each upload and count only the chunks of the current total ([795a792](https://github.com/stevendejongnl/Hoard/commit/795a792749da8028d45e1619f9688e36f9fb4b01))
* **config-save-progress:** measure the restart timeout and progress seconds with a clock ([622e145](https://github.com/stevendejongnl/Hoard/commit/622e1458fa1c8b10fa3fec0d8898e8d009948005))
* **config:** validate the detector backend and the chained band ([f0f9f54](https://github.com/stevendejongnl/Hoard/commit/f0f9f543b373e4439f04fb24363ea613aecee6f1))
* **control-layout:** shiftCard ignores a card that is not in the filter ([a358c41](https://github.com/stevendejongnl/Hoard/commit/a358c41287f0762abc97fc7303520c213bad4cb9))
* **control:** a restart that Hoard starts is noted as expected ([9306da8](https://github.com/stevendejongnl/Hoard/commit/9306da899cb733a1d3f1f0beb9d9a53665f9a160))
* **control:** answer 502 when the printer leaves out an object ([506731d](https://github.com/stevendejongnl/Hoard/commit/506731d61ad5cb985441118e10c800c23fe4c7b3))
* **control:** lock the cards while the printer cannot be reached ([30d6a7e](https://github.com/stevendejongnl/Hoard/commit/30d6a7e6d873c9e17555e44d07188f5b28ea70c0))
* **control:** note the printer power cut as soon as the printer switch is off ([670b629](https://github.com/stevendejongnl/Hoard/commit/670b629e5c9061fe7cf6f0031773249e930b92c4))
* **detection:** a failed round reports unavailable and keeps the interval ([956fa80](https://github.com/stevendejongnl/Hoard/commit/956fa8065c9ab6d3bd0b8ac7daac11eb6b305b08))
* **detection:** an unknown printer state no longer wipes the alert and the window ([3615c76](https://github.com/stevendejongnl/Hoard/commit/3615c7629dba056c22ffb3de474523e38b04676c))
* **detection:** cap the verdict ids at 500 per request ([080ca24](https://github.com/stevendejongnl/Hoard/commit/080ca2455fec048be4812d0f0ba284037ce8ef71))
* **detection:** do not save an emptied or out of range field, and bound the inputs ([339b91a](https://github.com/stevendejongnl/Hoard/commit/339b91aafa9dc950687a854284466460df434a53))
* **detection:** keep a raised alert in the status when the detector is down or detection is off ([bd0af09](https://github.com/stevendejongnl/Hoard/commit/bd0af09abe9a02af859157607bbbfc8eac37b6f3))
* **detection:** read the first JSON object of an answer with a decoder, not a regex ([1bc3273](https://github.com/stevendejongnl/Hoard/commit/1bc3273ceeebbcfd4f8e0eeda04849a8a0338c80))
* **detection:** suggest no threshold when false alarms score at or above the cap ([3812405](https://github.com/stevendejongnl/Hoard/commit/38124057fd4a8d638a0b53e4f3743c0a2bb780be))
* **energy:** log why an energy figure is missing ([5eee1a8](https://github.com/stevendejongnl/Hoard/commit/5eee1a8c8fcf7d066ef7313b5e6a5eb40b72c1dc))
* **enrichment:** match makerworld and printables by host and fetch only http urls ([6263868](https://github.com/stevendejongnl/Hoard/commit/6263868ffca81d7b276ee8b456060542fab73229))
* **enrichment:** one result shape for every fetcher, read a numeric layer height, log failures as warnings ([a5171ce](https://github.com/stevendejongnl/Hoard/commit/a5171ce30ff0c1d378bb1800c02e68711bf08582))
* **enrichment:** parse open graph tags with html.parser and decode entities ([6f51251](https://github.com/stevendejongnl/Hoard/commit/6f512512ddf0f0f7515a14f1969fa0c43219a4ae))
* **files:** an unreachable printer is a 502 and is not cached as a missing thumbnail ([4ed8cc4](https://github.com/stevendejongnl/Hoard/commit/4ed8cc4e4b75867cc90bd57610041abeaafc1f7f))
* **files:** bound the thumbnail cache and drop expired entries on store ([682a6a6](https://github.com/stevendejongnl/Hoard/commit/682a6a60026d1d7740a1eebc4e2fe38e72c168bb))
* **files:** write a size just under a megabyte in megabytes ([e91bad8](https://github.com/stevendejongnl/Hoard/commit/e91bad80b257f6942fa4f3314f30e09072cd22ea))
* **gcode-meta:** take filament_weight_total as grams without conversion ([68622da](https://github.com/stevendejongnl/Hoard/commit/68622da0ce24659c6b9fb56a47b1b23cbc6d0768))
* **history:** bound the page limit and offset ([5f6036f](https://github.com/stevendejongnl/Hoard/commit/5f6036fbbd70c160cf38950b170b5be2f66d58dc))
* **history:** flag pending costs on assign and answer 502 when recalculate fails ([613f843](https://github.com/stevendejongnl/Hoard/commit/613f843a2a3138a79e6d711df6cba888db5e6f5a))
* **history:** keep the list when a reload fails and ignore an answer to an older request ([74bd681](https://github.com/stevendejongnl/Hoard/commit/74bd6813ebe83017ccc5c523370c81d345f123b7))
* **history:** say why a spool or project choice failed and load the lists apart ([127204b](https://github.com/stevendejongnl/Hoard/commit/127204bb89182185d707ca5f30aa932ab9f316c2))
* **home-assistant:** an unreadable power or price sensor raises instead of reading as zero ([2b4f611](https://github.com/stevendejongnl/Hoard/commit/2b4f6110e1b72991e1e5bb98baf658f936094977))
* **home-assistant:** negative electricity prices are recorded and used, only missing data falls through ([2ccd257](https://github.com/stevendejongnl/Hoard/commit/2ccd2577bf58488da63adba876298885c859ad58))
* **home-assistant:** time out the statistics websocket exchange and log the failure as a warning ([b123e86](https://github.com/stevendejongnl/Hoard/commit/b123e86a21a58538606e48b9d124cc80cc888786))
* **influx:** escape backslashes and newlines in tags ([42b6fa0](https://github.com/stevendejongnl/Hoard/commit/42b6fa0c2b9b4a27054d7343707a95163c20cd5a))
* **influx:** send query windows in UTC, log failing queries and convert the HA statistics window ([025e154](https://github.com/stevendejongnl/Hoard/commit/025e15405ff199b9d9e96b0f5d078b0e7fd3c670))
* **logo:** give the layer mask a fixed id so a render does not change the markup ([a8c1d44](https://github.com/stevendejongnl/Hoard/commit/a8c1d44ab1cc632cfa0671d5a7637a88b342f77f))
* **main:** track every background task, log one-shot failures and await them before closing stores ([dca816b](https://github.com/stevendejongnl/Hoard/commit/dca816b90a797bc0c79402e983f574784278607d))
* **mcp:** a failing api call is a tool error and is audited ([39bbc0e](https://github.com/stevendejongnl/Hoard/commit/39bbc0ebd55b0f1ba8a2de70850ca9f5a2a0c9ab))
* **mcp:** answer invalid params for a malformed tools/call instead of failing ([30cc5a7](https://github.com/stevendejongnl/Hoard/commit/30cc5a7204b8e823943c701489d62677146447ae))
* **mjpeg:** cap the header and the frame size and keep one buffer ([ac80f21](https://github.com/stevendejongnl/Hoard/commit/ac80f21426a9288e110610ae9384e7e9c4e226fb))
* **moonraker:** cancel the tasks of a closed connection and await stop ([c68f89d](https://github.com/stevendejongnl/Hoard/commit/c68f89db60a4d8175611ef39c44e88391c34d756))
* **moonraker:** encode file and log names in download URLs and refuse names that climb out of the root ([012d6ee](https://github.com/stevendejongnl/Hoard/commit/012d6ee1393243bf566889be41dbd8f413f83eb2))
* **moonraker:** read the answer once and accept a non-object body ([3c058ba](https://github.com/stevendejongnl/Hoard/commit/3c058ba50ef1c13f7419cf7353258ffe0e5c24f7))
* **nfc:** an already aborted stop signal ends the scan and its listener is removed ([f832f0a](https://github.com/stevendejongnl/Hoard/commit/f832f0a797137e0f19ba8b88a3e1d2898f06f6b2))
* **notes:** show raw html in notes as text and drop script links ([b65e095](https://github.com/stevendejongnl/Hoard/commit/b65e095bf5e75c898d54417cb0660158e345f692))
* **notifications:** check the status of a reply, require a key and drop a subscription the server refused ([5b65ea1](https://github.com/stevendejongnl/Hoard/commit/5b65ea1e54810f98f587d05d9b8b270869f4fd61))
* **persistence:** an empty update leaves the row alone and an empty project patch is a 422 ([5141b9d](https://github.com/stevendejongnl/Hoard/commit/5141b9de8aa2f0c0eb1e4fa0b056edb1572c7de8))
* **persistence:** init_db points the default database at the injected connect ([f89c364](https://github.com/stevendejongnl/Hoard/commit/f89c3647074cd0d436ca8a81911683fc50556b7c))
* **persistence:** migrations only skip what exists and the project_files rebuild is atomic and only for old databases ([58d6164](https://github.com/stevendejongnl/Hoard/commit/58d61648824fb9c5aec017f132ecaf2780dd9e69))
* **persistence:** turn on foreign keys for every connection ([e43fb1f](https://github.com/stevendejongnl/Hoard/commit/e43fb1fd0b560d4fa768b6c24756ed872a438d2e))
* **power:** an unreadable switch poll does not hide the off to on change ([bd0d437](https://github.com/stevendejongnl/Hoard/commit/bd0d4375107f86a9a5caf782a11254c1bac6ab76))
* **power:** fail the shutdown when a pi switch cannot be read instead of cutting it ([eb816a8](https://github.com/stevendejongnl/Hoard/commit/eb816a85d83cec77c02de90e74fce8c9cf6fbbe7))
* **power:** note the power cut and reset the idle time only after the switch is off ([f152a93](https://github.com/stevendejongnl/Hoard/commit/f152a9341b51eda21fa0cbcd835bc14272525814))
* **power:** retry the firmware restart when the first post fails ([6a48ca9](https://github.com/stevendejongnl/Hoard/commit/6a48ca9543acfabd8e4642de72c3178ab2cb0b98))
* **power:** say why the printer power switch did not work ([ac74683](https://github.com/stevendejongnl/Hoard/commit/ac74683e839eaf3476adfdbbedabb6b40e03e84c))
* **predict:** bound the quantity, 404 for an unknown spool, price fallback, no error text in the 502 ([9c6a9fd](https://github.com/stevendejongnl/Hoard/commit/9c6a9fd1a1ee9063792883a445829098a61b87cc))
* **print-ready:** closing the confirmation resets it and ignores later printer states ([61a92c0](https://github.com/stevendejongnl/Hoard/commit/61a92c092c71d28918e7b46882c2a89de7b6f9fb))
* **printer-errors:** a null Klipper message does not hide the failure ([5f8aa9c](https://github.com/stevendejongnl/Hoard/commit/5f8aa9c40dbe290078250e92fbf588af07b3fe77))
* **prints:** find the cost of a print by its end time ([26f13f0](https://github.com/stevendejongnl/Hoard/commit/26f13f08bff056c4375919f383af152fd805c9a7))
* **prints:** photo routes keep job id and file name inside the photos folder ([2a8a9a7](https://github.com/stevendejongnl/Hoard/commit/2a8a9a77bb1facc12c564255ecb6705efaac80e4))
* **probe-offset:** a failed status read leaves the starting phase and says so ([d9649f1](https://github.com/stevendejongnl/Hoard/commit/d9649f1c76d909c15dd990b36a5e21719d9643cc))
* **project-detail:** catch failed actions, keep the current project and tell a server error from a missing project ([627fca2](https://github.com/stevendejongnl/Hoard/commit/627fca2a3608cb68dee6f5140b192b81cbd086c5))
* **project-files:** say why a file action failed and report from the current list ([88f9ce6](https://github.com/stevendejongnl/Hoard/commit/88f9ce6cd0e71275c81af9cdbe2d8bf93cb08644))
* **projects:** a failed refresh answers 502 and keeps the stored print stats ([ed717e0](https://github.com/stevendejongnl/Hoard/commit/ed717e08bb5bee3390063c226c619a3c2fc188b5))
* **projects:** a link or print of another project is a 404 and is kept ([21a7428](https://github.com/stevendejongnl/Hoard/commit/21a7428fc07aaf74df689c735ca55fe27ea6405d))
* **projects:** add_file by path only accepts gcode ([d5c1d91](https://github.com/stevendejongnl/Hoard/commit/d5c1d910e220aa29e284d5fac766330cc0295c33))
* **projects:** keep only the last part of an uploaded file name ([96a6fc3](https://github.com/stevendejongnl/Hoard/commit/96a6fc3ee8cf248295835d72d8f83c97cf96298e))
* **push:** a failing endpoint does not stop the other subscriptions and sends time out ([a62eee5](https://github.com/stevendejongnl/Hoard/commit/a62eee58c4ff20de43ce945d14a67d7da5103e13))
* **push:** type the subscription keys and require an https endpoint ([fab819c](https://github.com/stevendejongnl/Hoard/commit/fab819c528c464bf1ba9929c5c2062252b338448))
* **recorder:** a snapshot never overwrites a photo or leaves its directory ([4fd5dca](https://github.com/stevendejongnl/Hoard/commit/4fd5dcac720f3b9ee2595d01ff4146ca0180ddd3))
* **recorder:** leave out a print that has no start time ([1613038](https://github.com/stevendejongnl/Hoard/commit/16130388ddc595a7129208f1f2d5e0a4d9b55c46))
* **recorder:** log a failing history handler and record a print when the charge fails ([a0cfba4](https://github.com/stevendejongnl/Hoard/commit/a0cfba400781f5cf5ea33256be968da06c7e4ee9))
* **recorder:** skip a print that is being recorded already ([c4f4969](https://github.com/stevendejongnl/Hoard/commit/c4f4969305aed7180a7b3df9431fcde90536416e))
* **recorder:** store the database before influx so reconcile repairs a failed store ([515883a](https://github.com/stevendejongnl/Hoard/commit/515883a56852e0248843980ce85f8389e57e5f9a))
* **router:** a malformed percent escape or a project id with trailing characters gives null ([739804d](https://github.com/stevendejongnl/Hoard/commit/739804d375393b3129cfc23fb0f6a01106898619))
* **search:** drop an answer to an older query and keep the cursor in the list ([cfd1318](https://github.com/stevendejongnl/Hoard/commit/cfd131884727a337cb529b99038c983298df3a15))
* **spools:** clamp the weight left from a tag at zero ([f44650b](https://github.com/stevendejongnl/Hoard/commit/f44650b9dd11bbee53fc9d19f0c18c2a41b3e15b))
* **spools:** record the grams a charge took off, not the grams asked ([e7dd832](https://github.com/stevendejongnl/Hoard/commit/e7dd8324213e2e751df7d7742ca4e92f3d791067))
* **sse:** the printer state poll isolates failing handlers and logs errors ([a0412cd](https://github.com/stevendejongnl/Hoard/commit/a0412cd92c9bbd2ac10ed5c1123986f8d969df95))
* **status-bar:** fall back to a forgetful accent storage when the browser blocks it ([fbde9ae](https://github.com/stevendejongnl/Hoard/commit/fbde9ae4bcf2d042a536d28d913ec06208d5cb4c))
* **stream:** isolate each handler and drop data that is not an object ([bfdf1f1](https://github.com/stevendejongnl/Hoard/commit/bfdf1f13a71cff067279ec620bead17562ea88fa))
* **stream:** subscribe when reading starts and bound the queue of a slow client ([74db670](https://github.com/stevendejongnl/Hoard/commit/74db670cb0d452f750de11fe80e6003c806e939c))
* **switches:** a boolean timeout falls back to the default ([4821396](https://github.com/stevendejongnl/Hoard/commit/4821396c17b162b5e72a1d766f4690fc0cacd8cc))
* **validation:** format large and fractional numbers in full ([427fbd6](https://github.com/stevendejongnl/Hoard/commit/427fbd6ce9bb5fdadd9838aa69ae1ca2e3632745))
* **vision:** a probability that is not finite makes the detector unavailable ([5c874fe](https://github.com/stevendejongnl/Hoard/commit/5c874fe44db1ea7139ff3a84e1cd6cfb76e85a4d))
* **webcams:** check the webcam index against the list ([c4833ff](https://github.com/stevendejongnl/Hoard/commit/c4833ffcff20bd1d6298c28d44ef74d66b8ef2ef))
* **webcams:** close the client when the stream fails and refuse bad camera answers ([e0d8ca6](https://github.com/stevendejongnl/Hoard/commit/e0d8ca66451c31c8cce42d41d79af0bea545543a))

### Code Refactoring

* **api:** let a call take the function that sends the request ([3e11d44](https://github.com/stevendejongnl/Hoard/commit/3e11d447d347e0ea6a6ece25e38ad91479fddef4))
* **control:** let the switch routes take the settings from a provider ([98b91b1](https://github.com/stevendejongnl/Hoard/commit/98b91b184d5e362b79f41101d8ff6bf248fa9269))
* **detection:** let the status route take the settings from a provider ([3a75bab](https://github.com/stevendejongnl/Hoard/commit/3a75bab888372b9f3b53ba2af156461acb09ce16))
* **home-assistant:** let the sensor readers take the settings and the history readers ([c04566b](https://github.com/stevendejongnl/Hoard/commit/c04566b1fceffab5102b684b0e018f1cd378e283))
* **notifications:** let the json request take the function that sends it ([b52e217](https://github.com/stevendejongnl/Hoard/commit/b52e217029f2bbe2ec2990cd6a2682f964533c5c))
* **prints:** let the photo routes take the photos directory from a provider ([7bc1133](https://github.com/stevendejongnl/Hoard/commit/7bc113302f8cb48467d3633c185ffd73667a32c6))
* **temperatures:** the history route takes the printer by injection ([a501aed](https://github.com/stevendejongnl/Hoard/commit/a501aedd18e392fdb8774cdba6d99187a3608c82))
* **uploads:** let the routes take the uploads directory from a provider ([6fd02d7](https://github.com/stevendejongnl/Hoard/commit/6fd02d708cdd78944eaca823b7983dcf82cb9d1c))

### Documentation

* **readme:** adding a file by name accepts only G-code ([45e6efc](https://github.com/stevendejongnl/Hoard/commit/45e6efc291dbf6e72b9ed19b8a6f07c5a8e277b2))

## [1.77.0](https://github.com/stevendejongnl/Hoard/compare/v1.76.0...v1.77.0) (2026-12-01)

### Features

* **dashboard:** plain right-aligned values and compact parameter rows ([3fd81cc](https://github.com/stevendejongnl/Hoard/commit/3fd81cc9fd61363bf7b0e2ac825d752d3e7f9a27))
* **dashboard:** power and energy in the right column, with a one-line ladder ([716c5b1](https://github.com/stevendejongnl/Hoard/commit/716c5b10a2ef8ffe1305d4f61bb3ebd3f37fbe66))

### Bug Fixes

* **dashboard:** a narrow window keeps everything on its own line ([6c683b7](https://github.com/stevendejongnl/Hoard/commit/6c683b7c60e860011f0465f1da7323f5097a7acb))
* **dashboard:** every column scrolls when it does not fit ([71085b9](https://github.com/stevendejongnl/Hoard/commit/71085b92b66ad9c281d311ab6334f7c4eb974894))
* **dashboard:** pause print stays on one line in a narrow window ([5031a2c](https://github.com/stevendejongnl/Hoard/commit/5031a2c31f6bd7e4e80ffdb24de7527b8c8c6595))
* **dashboard:** the right column matches the design: one space before the gram, a 32 px predictor header, one line under power ([997df10](https://github.com/stevendejongnl/Hoard/commit/997df109adabdbd46b7a2d0925cf0324c42a8f14))
* **dashboard:** the temperature graph keeps one height and draws to its width ([3201ddb](https://github.com/stevendejongnl/Hoard/commit/3201ddbb36d69ad9caa63b1a4a7a1dceab04e285))
* **history:** an accented field keeps its colour ([faf158f](https://github.com/stevendejongnl/Hoard/commit/faf158f94e312c1872a6bc1fbb4d1c757001b647))

### Documentation

* screenshots of the tidy dashboard ([a1d85f5](https://github.com/stevendejongnl/Hoard/commit/a1d85f5c85785dc0b61b431e89ca72b138714fc5))

## [1.76.0](https://github.com/stevendejongnl/Hoard/compare/v1.75.0...v1.76.0) (2026-12-01)

### Features

* **dashboard:** start and shut down the printer from a ladder of switches ([1f57f6e](https://github.com/stevendejongnl/Hoard/commit/1f57f6eaea547a72706b10ec6b8d62dfb63c0c75))
* **dashboard:** words of the power ladder and the power sequence requests ([8d94d59](https://github.com/stevendejongnl/Hoard/commit/8d94d5914cd6ed75fc1423c93a560feed2055893))
* **deploy:** start and shut down the Pi and the printer in order ([f33e2da](https://github.com/stevendejongnl/Hoard/commit/f33e2da0b64e5e7cb087dd0eacfc32efcd49891a))
* **power:** energy of today and of the running print ([735b82c](https://github.com/stevendejongnl/Hoard/commit/735b82cbd236b78e3fff28ff656e8a830d2909ad))
* **power:** read how a switch gets ready and shuts down from HA_SWITCHES ([93f3746](https://github.com/stevendejongnl/Hoard/commit/93f374631367597337151c1e37553af9e1ac0110))
* **power:** routes to start, shut down and stop the power sequence ([acd7fd9](https://github.com/stevendejongnl/Hoard/commit/acd7fd90868003014cf071fa08e0cedc9dea8b06))
* **power:** say which run failed and which step is a computer ([276109a](https://github.com/stevendejongnl/Hoard/commit/276109a332bd973b6ac6baccebca38e8ba071e24))
* **power:** sequence that starts and shuts down the printer's chain ([8806f10](https://github.com/stevendejongnl/Hoard/commit/8806f10612e00f6d6878bc0f4a36a31deee1d72e))

## [1.75.0](https://github.com/stevendejongnl/Hoard/compare/v1.74.0...v1.75.0) (2026-11-30)

### Features

* **dashboard:** a split view with camera and stop buttons, and zooming into the camera ([4eeabe7](https://github.com/stevendejongnl/Hoard/commit/4eeabe7b0825145c919f3c2ac5c389489e94f5ae))

## [1.74.0](https://github.com/stevendejongnl/Hoard/compare/v1.73.0...v1.74.0) (2026-11-30)

### Features

* **spools:** one loaded spool, a spool picker when starting a print, and weight taken off when it ends ([b017312](https://github.com/stevendejongnl/Hoard/commit/b017312cbae1090da3efa30c53ea93db0f80bba2))

## [1.73.0](https://github.com/stevendejongnl/Hoard/compare/v1.72.0...v1.73.0) (2026-11-06)

### Features

* **probe:** a guided dialog measures the offset of the probe, shows the old and the new offset and hands over to the save dialog ([8a70412](https://github.com/stevendejongnl/Hoard/commit/8a70412494e4b2bb8566b3a397bd5eab618d3272))
* **probe:** the camera view has a button that applies the babystep to the probe offset and opens the save dialog ([2291f83](https://github.com/stevendejongnl/Hoard/commit/2291f8370d8969ea97b524ba461f7e590d469727))
* **probe:** the probe calibration and the apply of a babystep are calibration steps, and the offset of the probe can be read ([5f7c121](https://github.com/stevendejongnl/Hoard/commit/5f7c121d9d8fcaaf9c67c57f3a46c5b1857b7cf0))

### Documentation

* **readme:** the calibration card measures the probe offset in a guided dialog ([665acc4](https://github.com/stevendejongnl/Hoard/commit/665acc4224ef3af280c39870e40c885154035d0f))

## [1.72.0](https://github.com/stevendejongnl/Hoard/compare/v1.71.0...v1.72.0) (2026-11-06)

### Features

* **config:** a save dialog that holds to save, follows the restart until Klipper is ready, and opens from the calibration card ([5c7caee](https://github.com/stevendejongnl/Hoard/commit/5c7caee71838298981a40fa7089ecfd5e48cbf99))

### Bug Fixes

* **config:** the save config button has a row of its own in the calibration card ([4a50cba](https://github.com/stevendejongnl/Hoard/commit/4a50cba842a5a89dd0b021c930c0c2150e0780ce))

### Documentation

* **readme:** the calibration card saves the result to the printer's config ([e060720](https://github.com/stevendejongnl/Hoard/commit/e060720b1445c952ce89e6f8424cd396c76540db))

## [1.71.0](https://github.com/stevendejongnl/Hoard/compare/v1.70.0...v1.71.0) (2026-11-06)

### Features

* **config:** pending changes can be read, and saving runs SAVE_CONFIG when idle and expects the restart ([6477481](https://github.com/stevendejongnl/Hoard/commit/64774816a0ffa6021a70fa8f05830562ae007064))

## [1.70.0](https://github.com/stevendejongnl/Hoard/compare/v1.69.0...v1.70.0) (2026-11-05)

### Features

* **camera:** a view menu with fit, fill and stretch, rotate and flip, a snapshot with the same turns, and a switch button only with more than one camera ([2360a4a](https://github.com/stevendejongnl/Hoard/commit/2360a4aaee4c1c33f3fe7bf16959b8f360806ac8))
* **camera:** a view of a camera: fit, fill or stretch, quarter turns and flips, kept for each camera in the browser ([5fde139](https://github.com/stevendejongnl/Hoard/commit/5fde1391cff7a409f6359852e6bd4de7aa8c5b62))
* **camera:** the camera shows the measured frame rate, with the target as secondary text ([f100168](https://github.com/stevendejongnl/Hoard/commit/f100168ef2419906f95e8cd69fdf1d0d7dfeb050))
* **camera:** the frame rate is measured in the relay, and the list shows it for each camera ([f3ef57a](https://github.com/stevendejongnl/Hoard/commit/f3ef57af887e5698d5303dabc221ad847f5993b4))
* **control:** starting a print while the printer is off switches the power on and waits for Klipper ([8f5c5e1](https://github.com/stevendejongnl/Hoard/commit/8f5c5e18d5f79fdc6e752fd4f0512c5ad0ca29ca))

### Bug Fixes

* **camera:** the two flip buttons have their own names, and the README says what the camera does now ([0981b12](https://github.com/stevendejongnl/Hoard/commit/0981b126e8b878cb221d81480210f2f2deb0f62c))
* **camera:** while nothing is measured the camera shows its target as before, so the screens keep their pixels ([c75b42b](https://github.com/stevendejongnl/Hoard/commit/c75b42bdd95ef0af408f6aa8f46ba809a1d318b3))

## [1.69.0](https://github.com/stevendejongnl/Hoard/compare/v1.68.0...v1.69.0) (2026-11-05)

### Features

* **mcp:** changing the auto power-off needs the approval of a person ([94799e4](https://github.com/stevendejongnl/Hoard/commit/94799e41d4ef35bf5b1fc2991b659fd92614bd06))
* **mcp:** switching the power off needs the approval of a person ([82515a4](https://github.com/stevendejongnl/Hoard/commit/82515a4af48ed42e5dbbdbf679e470070e53e5ef))
* **power:** the dashboard shows when the power goes off, with keep on and cancel, and what a switch powers ([619b2a6](https://github.com/stevendejongnl/Hoard/commit/619b2a6f5157a8d48aa2252e5cd4936e59708543))
* **switches:** a switch has a description, and the printer power says Klipper needs it for the MCU ([c7f802f](https://github.com/stevendejongnl/Hoard/commit/c7f802f57dd3255cd7a6b4b17a7dc2a1e683b393))

## [1.68.0](https://github.com/stevendejongnl/Hoard/compare/v1.67.0...v1.68.0) (2026-11-05)

### Features

* **power:** a power-off that Hoard does is expected, and the power-on waits until Klipper is ready ([5313a0d](https://github.com/stevendejongnl/Hoard/commit/5313a0d5b868d51c9f5710d9abbf972eb5100e05))
* **power:** the expected power-off follows the switch state, and a power-on from anywhere brings Klipper back ([35b9dd2](https://github.com/stevendejongnl/Hoard/commit/35b9dd27f4130a529dcbfd4ebd8e332539145e85))
* **power:** the printer is switched off after a set idle time by Hoard, with settings, routes and a background watch ([9f3ba3a](https://github.com/stevendejongnl/Hoard/commit/9f3ba3ac307faea328f3bf76dd7a3720a9c305ed))
* **power:** the printer is switched off after a set idle time, and can be postponed or canceled ([18faac9](https://github.com/stevendejongnl/Hoard/commit/18faac970caff2ac169bb2499d5b2d0769e7015c))

### Documentation

* **readme:** the printer is switched off by itself after a set idle time ([78e7ec3](https://github.com/stevendejongnl/Hoard/commit/78e7ec3b5a8faf97f3b5285872043e69b190583d))

## [1.67.0](https://github.com/stevendejongnl/Hoard/compare/v1.66.0...v1.67.0) (2026-11-05)

### Features

* **files:** upload_gcode returns a SHA-256 and checks it against the original ([d9019df](https://github.com/stevendejongnl/Hoard/commit/d9019df0b617dc6d84cf1919d20513c6a639ca9b))

## [1.66.0](https://github.com/stevendejongnl/Hoard/compare/v1.65.0...v1.66.0) (2026-11-05)

### Features

* **control:** no load and unload buttons on the extruder card ([cdaa81c](https://github.com/stevendejongnl/Hoard/commit/cdaa81c716d37385768b15119141b1cc4f742354))
* **files:** upload G-code as text, so an MCP client can put a file on the printer ([aef9e0f](https://github.com/stevendejongnl/Hoard/commit/aef9e0f22deff87f1d7cbe7848161efe362f4b9a))
* **mcp:** request_control_access waits for the answer; a request lasts 30 seconds ([f65169d](https://github.com/stevendejongnl/Hoard/commit/f65169d2dae2ba8b8abeb31350518d7c37a26232))
* **mcp:** upload_gcode and start_print need the approval of a person ([b28e391](https://github.com/stevendejongnl/Hoard/commit/b28e391a07378350e7f7e66b972792b3a1749cc9))

## [1.65.0](https://github.com/stevendejongnl/Hoard/compare/v1.64.1...v1.65.0) (2026-11-05)

### Features

* **control:** a console with times, search, filters and follow ([b6cbf8f](https://github.com/stevendejongnl/Hoard/commit/b6cbf8fc6b7cf3ce39e5a8311aaecf64dfb60681))
* **control:** list macros with their description and the category from Fluidd ([bad98c8](https://github.com/stevendejongnl/Hoard/commit/bad98c8f7d959b49b666af8746125bc29064fe61))
* **control:** macros in the categories of Fluidd, a row each with its description ([cff7f7c](https://github.com/stevendejongnl/Hoard/commit/cff7f7cd1870fa5dd08cee08b9eafaeb3d9552ef))

## [1.64.1](https://github.com/stevendejongnl/Hoard/compare/v1.64.0...v1.64.1) (2026-11-05)

### Bug Fixes

* bed mesh card says no mesh loaded when Klipper sends one empty row ([e0638ba](https://github.com/stevendejongnl/Hoard/commit/e0638ba516efb26ab88605ac22b3f73c1f412b42))

## [1.64.0](https://github.com/stevendejongnl/Hoard/compare/v1.63.0...v1.64.0) (2026-11-05)

### Features

* **api:** a refused value says which field, the limit and what was sent, in one sentence ([845541f](https://github.com/stevendejongnl/Hoard/commit/845541fb4ce78caaff85877404e6cb38edb22a38))

## [1.63.0](https://github.com/stevendejongnl/Hoard/compare/v1.62.0...v1.63.0) (2026-11-05)

### Features

* **mcp:** a grant of control covers one MCP session, not every session of the token ([12a154c](https://github.com/stevendejongnl/Hoard/commit/12a154c2b650ec168fefde9383812127f876c165))
* **mcp:** the refusal says whether access was denied, is waiting, was taken back or ran out ([d0976fc](https://github.com/stevendejongnl/Hoard/commit/d0976fcd835dc1ef8c50ed66031c604e1123d5a0))

## [1.62.0](https://github.com/stevendejongnl/Hoard/compare/v1.61.0...v1.62.0) (2026-11-05)

### Features

* **control:** errors from the printer name the cause and say what to do ([432845e](https://github.com/stevendejongnl/Hoard/commit/432845e2f33f3ee99ef8ec119632147944dac8c0))

### Documentation

* **readme:** screenshots of the Control and System pages, and the old ones taken again with the Control tab ([6c3005a](https://github.com/stevendejongnl/Hoard/commit/6c3005adb09fb05f38a73b1bd5c1618e1a1b5bb8))

## [1.61.0](https://github.com/stevendejongnl/Hoard/compare/v1.60.0...v1.61.0) (2026-11-04)

### Features

* **control:** a slim Klipper banner with the restarts and the logs, and a link to Fluidd or Mainsail in the top bar ([b440f8c](https://github.com/stevendejongnl/Hoard/commit/b440f8cc87d1a47adf0a0d729d5eb920139ce37d))
* **control:** the state and message of Klipper, restart, the logs, and the web clients of the printer host ([eac97c7](https://github.com/stevendejongnl/Hoard/commit/eac97c7a5412ad283784b5e6bf6299f1675f965e))

### Documentation

* the Klipper banner and the link to Fluidd or Mainsail ([c4b9fb6](https://github.com/stevendejongnl/Hoard/commit/c4b9fb6d41ce359088d9c314d8a0f68bfc242b69))

## [1.60.0](https://github.com/stevendejongnl/Hoard/compare/v1.59.0...v1.60.0) (2026-11-04)

### Features

* **control:** an assistant needs the person's approval, given on the dashboard, to move or heat the printer ([ebd6ab7](https://github.com/stevendejongnl/Hoard/commit/ebd6ab70dfd5921f95188bb61bcccd2f01517759))
* **control:** one status for the cards, and a fan chosen by name ([ddcdb62](https://github.com/stevendejongnl/Hoard/commit/ddcdb625c06cb0fdf1b3dbe5b9859adc42eca656))
* **control:** printer commands with a lock while printing ([8fe801a](https://github.com/stevendejongnl/Hoard/commit/8fe801a3a6b1dd631896f9c5d90f6378d96407d9))
* **control:** store the layout of the Control page on the server, one for the desktop and one for the phone ([1640d55](https://github.com/stevendejongnl/Hoard/commit/1640d55e6e1b9f16a41a1b284b385a578d8cbe7c))
* **control:** the bed mesh, macros and console cards ([33939c7](https://github.com/stevendejongnl/Hoard/commit/33939c7ec089c9e7f45c31000cc807135cb2e4bd))
* **control:** the calibration card, with the manual probe and the result of the screws tilt adjust ([69b1b6a](https://github.com/stevendejongnl/Hoard/commit/69b1b6a6f5646dc3b119501d27678435993a5469))
* **control:** the camera card and the move and home card ([1858ccc](https://github.com/stevendejongnl/Hoard/commit/1858cccdc8ea4a7e0fff4e3111fbbab3246879da))
* **control:** the camera on a screen of its own, with the move controls and the Z babystep ([cfffa37](https://github.com/stevendejongnl/Hoard/commit/cfffa3712e2c5cfa6c1fb5b18047317ffff68f11))
* **control:** the cards of the Control page, and reading, moving, spanning and hiding them ([947305f](https://github.com/stevendejongnl/Hoard/commit/947305f937a4d527644528b77dd7892f725c059c))
* **control:** the console lines and the manual probe in the status ([54a17da](https://github.com/stevendejongnl/Hoard/commit/54a17da61381bb5834f312abc06de629a8f88729))
* **control:** the Control page, with its list, card grid, edit layout, lock note and automatic saving ([3df853d](https://github.com/stevendejongnl/Hoard/commit/3df853dc54f6698abebfcc8fbc4be041e42c430a))
* **control:** the popup in which a person allows an assistant to control the printer, and takes the access back ([1411a52](https://github.com/stevendejongnl/Hoard/commit/1411a52e580ca9c4696c029d4b79eaecf08cbc57))
* **control:** the probe is moved by hand in steps ([2d7caab](https://github.com/stevendejongnl/Hoard/commit/2d7caab239ae2a1f1bca1baaed438e966b1d8e65))
* **control:** the shared part of the cards: frame, sending a command, saying what the printer refused ([79813da](https://github.com/stevendejongnl/Hoard/commit/79813dab6f7ccf85b5a0ee416c6bc6176d67807f))
* **control:** the speed, flow, fans and Z offset card ([4c29d2d](https://github.com/stevendejongnl/Hoard/commit/4c29d2d71686f9875f54dc4bc38e61a8cd3fea0f))
* **control:** the temperatures card with presets, and the extruder card ([ad79510](https://github.com/stevendejongnl/Hoard/commit/ad795106c2c4da3e91cc056f1bf02535750ba6a7))

### Bug Fixes

* **control:** the camera card has a height of its own, and the layout starts as in the design ([fdde3bb](https://github.com/stevendejongnl/Hoard/commit/fdde3bb681463d1626f7e02df349409160d34ebf))
* **control:** the edit bar of a card has no repeated title, and the phone strip has no second title ([fb8aeb5](https://github.com/stevendejongnl/Hoard/commit/fb8aeb5189b51adc1e30ffb0cc13691e22ede493))

### Documentation

* the Control page in the README ([8dabed2](https://github.com/stevendejongnl/Hoard/commit/8dabed223e3591d3778c32cad1fcffc0b8461dcc))

## [1.59.0](https://github.com/stevendejongnl/Hoard/compare/v1.58.0...v1.59.0) (2026-11-04)

### Features

* **system:** an icon on every page of the list, a clear heading above each group and a pill for the open page ([ed7aeb2](https://github.com/stevendejongnl/Hoard/commit/ed7aeb2ac5e4bf8c7f999624771cad568c620c9c))

## [1.58.0](https://github.com/stevendejongnl/Hoard/compare/v1.57.0...v1.58.0) (2026-11-04)

### Features

* **detection:** the settings save by themselves after a pause, so there is no Save button ([5e6fd7f](https://github.com/stevendejongnl/Hoard/commit/5e6fd7f3cbf0cc9367ce262178691c020c879110))
* **system:** related report sections on one page, listed by heading, with Faults and detection as pages ([2d9a220](https://github.com/stevendejongnl/Hoard/commit/2d9a2205990e1a35324dc3c54ba4aaedd9581105))

## [1.57.0](https://github.com/stevendejongnl/Hoard/compare/v1.56.0...v1.57.0) (2026-11-04)

### Features

* **system:** tabs for the report sections and failure detection, and a fault history behind a toggle ([7b82166](https://github.com/stevendejongnl/Hoard/commit/7b821664ff967f8f3c0ad3a6ebd86f47e6a9e29d))

## [1.56.0](https://github.com/stevendejongnl/Hoard/compare/v1.55.0...v1.56.0) (2026-11-04)

### Features

* **detection:** an unavailable detector names the failure and says what to check ([ead89f8](https://github.com/stevendejongnl/Hoard/commit/ead89f8392c7ee83aea7d3a68a3f1292b9424600))

## [1.55.0](https://github.com/stevendejongnl/Hoard/compare/v1.54.0...v1.55.0) (2026-11-04)

### Features

* **screenshots:** the screenshots show failure detection, from sample data of a failed print ([07cb1bb](https://github.com/stevendejongnl/Hoard/commit/07cb1bbd0bfe924133829e183b81c3b32b39fd78))

## [1.54.0](https://github.com/stevendejongnl/Hoard/compare/v1.53.0...v1.54.0) (2026-11-04)

### Features

* **detection-ui:** the banner above every page, the strip under the camera, and the detections route ([e169a1c](https://github.com/stevendejongnl/Hoard/commit/e169a1c1db5419e0f169801bc148d6a6d30d213c))
* **detection-ui:** the detections page, one dense row per alert with bulk labelling ([cfc809f](https://github.com/stevendejongnl/Hoard/commit/cfc809f24fe3603f4fc91b52059a507bcda3bcbf))
* **detection-ui:** the settings of failure detection on the system page ([199b750](https://github.com/stevendejongnl/Hoard/commit/199b750d826880d499695d70af85e1613a3201b7))
* **detection-ui:** the settings say plainly when the camera image is sent out of the network ([59a9401](https://github.com/stevendejongnl/Hoard/commit/59a940112c36d2edc95cb036640ba488f62f0116))
* **detection-ui:** the status strip, the failed print banner and the frame with its boxes ([0af7919](https://github.com/stevendejongnl/Hoard/commit/0af7919140bf0e3bb5e4b322176409b9079e3b94))
* **detection-ui:** types, calls and words for the detection screens ([3a69bfe](https://github.com/stevendejongnl/Hoard/commit/3a69bfe3eaa18d2a5107867bbcdb1ad1c39ab3da))
* **detection:** a vision model as detector, a chain of two, and a backend chosen in the settings ([8732fd2](https://github.com/stevendejongnl/Hoard/commit/8732fd28c27a18f9ffb3858b4c8555410b361f54))
* **detection:** detector address from the environment, tunable values in the database ([2d93a70](https://github.com/stevendejongnl/Hoard/commit/2d93a70e200ddb906d69869592df44812b2cefdf))
* **detection:** download the labelled frames as a dataset ([ad3124c](https://github.com/stevendejongnl/Hoard/commit/ad3124c3018edd0e613f36cf8507c6976680f9d8))
* **detection:** keep each alert with its camera frame, and let the owner label it ([13a9049](https://github.com/stevendejongnl/Hoard/commit/13a9049e730ea97332fe14fec8c5dc80a76c7967))
* **detection:** routes for the status, the settings, the alerts and their verdicts ([23a16a6](https://github.com/stevendejongnl/Hoard/commit/23a16a68c36c205bfea4d34ab98763011f8a4626))
* **detection:** run the watcher all the time and count an alert as a fault ([9c07a27](https://github.com/stevendejongnl/Hoard/commit/9c07a27b677f28263372e5a3a374258f5f312fce))
* **detection:** save, notify and optionally pause when a print looks failed ([d7dd21f](https://github.com/stevendejongnl/Hoard/commit/d7dd21ffb97f9141685128fff794372d4b3077ec))
* **detection:** score a labelled image set per tier and show the rates at each threshold ([101bb1d](https://github.com/stevendejongnl/Hoard/commit/101bb1dc102a024ef66e40fbe59462209a213597))
* **detection:** start the print failure monitor with the app when a detector is set ([a9ceda9](https://github.com/stevendejongnl/Hoard/commit/a9ceda9d6bbd93041018740aa272e1bded7284c8))
* **detection:** suggest a threshold from the verdicts ([5fe1ead](https://github.com/stevendejongnl/Hoard/commit/5fe1eadc7a0ed289826c5c5c7ff9f9bbea7d5d14))
* **detection:** swappable print failure detectors and the Obico ml_api client ([3c254fc](https://github.com/stevendejongnl/Hoard/commit/3c254fc7f604cd3d4dc6a5d2635a363cc8a2d468))
* **detection:** tell a failing print from one noisy frame ([e7e761c](https://github.com/stevendejongnl/Hoard/commit/e7e761c875d22b8dbf2c7c1d6d01811c72f94220))
* **detection:** watch the camera during a print and alert once per failure ([0e3c1d9](https://github.com/stevendejongnl/Hoard/commit/0e3c1d96eb1e72510a7dc8d0e0292ed85943f1e0))
* **k8s:** an optional deployment of Obico's ml_api that only Hoard can reach ([018e0cb](https://github.com/stevendejongnl/Hoard/commit/018e0cbfabd14b56aa9ec239ba7ac43c19142bc6))

### Bug Fixes

* **detection-ui:** spacing, stacked phone banner and a phone table that keeps its verdict buttons ([6a33822](https://github.com/stevendejongnl/Hoard/commit/6a33822180ab04c5c364b52f66f86fcca39485ea))
* **detection:** leave the vision model room to think and answer ([96811da](https://github.com/stevendejongnl/Hoard/commit/96811da032ebec2a6186ce1af094270f35af1b4f))
* **detection:** the report says one image and not one images ([948eb0b](https://github.com/stevendejongnl/Hoard/commit/948eb0bdfbb1da049117c2526b312f35c32f0ab5))
* **detection:** wait 30 seconds for the detector and size its pod from a real run ([d420118](https://github.com/stevendejongnl/Hoard/commit/d420118b53280ff4ab1757a82d2fe129d6bcd901))

### Documentation

* **detection:** the readme and the example settings tell about failure detection ([3ea579c](https://github.com/stevendejongnl/Hoard/commit/3ea579cd0fd5a46630062a4fc6ddd4a935c2a67a))

## [1.53.0](https://github.com/stevendejongnl/Hoard/compare/v1.52.0...v1.53.0) (2026-11-03)

### Features

* **projects:** show the gcode thumbnail on a project file and name a 3MF as 3MF ([92f14bf](https://github.com/stevendejongnl/Hoard/commit/92f14bf91529b5f885c29dd5b3bc1ce15ff010dc))

## [1.52.0](https://github.com/stevendejongnl/Hoard/compare/v1.51.0...v1.52.0) (2026-11-02)

### Features

* **projects:** set a project cover from a printer image or an address, and import printer files ([2304fa6](https://github.com/stevendejongnl/Hoard/commit/2304fa60a181516b6f0c10fe1afff8bdbcc4c549))

## [1.51.0](https://github.com/stevendejongnl/Hoard/compare/v1.50.0...v1.51.0) (2026-11-02)

### Features

* **progress:** blend the slicer progress with the file position like Fluidd ([9a76ae4](https://github.com/stevendejongnl/Hoard/commit/9a76ae4b7bd705072cae976a6ea7d3eface82129))

## [1.50.0](https://github.com/stevendejongnl/Hoard/compare/v1.49.0...v1.50.0) (2026-11-02)

### Features

* **switches:** switches in the configured order, and a switch that needs another ([aaa56cf](https://github.com/stevendejongnl/Hoard/commit/aaa56cf55ba842173a8fa0b783abf4fbac91a0cd))
* **switches:** switching off first switches off what needs it ([1c5f20b](https://github.com/stevendejongnl/Hoard/commit/1c5f20bc65620fc3c015b18d6503e75df3714ce3))
* **switches:** the panel shows the switches in order, locks what needs a switch that is off, and refreshes ([d539ebe](https://github.com/stevendejongnl/Hoard/commit/d539ebe9e5e74978c0e1df9dd724c3ea6796bde7))

### Documentation

* **switches:** HA_SWITCHES as a JSON list with order and requires ([211f13f](https://github.com/stevendejongnl/Hoard/commit/211f13fcf80969305c34a18393b748966d586964))

## [1.49.0](https://github.com/stevendejongnl/Hoard/compare/v1.48.0...v1.49.0) (2026-10-30)

### Features

* **phone:** pull to refresh on every page, and no Choose rows without rows ([8b158f9](https://github.com/stevendejongnl/Hoard/commit/8b158f98dff5c2fe3313430d5697e61aef1a62ba))

### Bug Fixes

* **system:** the system load is rounded ([8b0a5f7](https://github.com/stevendejongnl/Hoard/commit/8b0a5f7b6d11e2c88fb26081474f1146b284c560))

## [1.48.0](https://github.com/stevendejongnl/Hoard/compare/v1.47.1...v1.48.0) (2026-10-30)

### Features

* **system:** faults are detected, kept in a history, and rows can be hidden ([e4908e2](https://github.com/stevendejongnl/Hoard/commit/e4908e237f6b2591acb7f3da0247e4375ca9a0b6))
* **system:** GET /api/system reports the host and control boards as sections ([fe4d6a7](https://github.com/stevendejongnl/Hoard/commit/fe4d6a71eecc92ce9f02b59b0782d17ac8a61a36))
* **system:** the System page, with a fault count on its tab and rows to choose ([8843230](https://github.com/stevendejongnl/Hoard/commit/8843230de9cb95d5ec23a414d727dc6224b2afbe))

### Bug Fixes

* **dialog:** questions show an in-app dialog instead of the native one ([8d12e11](https://github.com/stevendejongnl/Hoard/commit/8d12e11f41a7c4e0026bf60e87d4c8a0500859ed))

### Documentation

* the README describes the System page ([6a79901](https://github.com/stevendejongnl/Hoard/commit/6a799016a588cb14f9cc41f7656a292352fcc6e9))
* the System line of the README reads like the others ([c9acb5b](https://github.com/stevendejongnl/Hoard/commit/c9acb5bf3c864964118231f3b9ad88e54f8e9cd4))

## [1.47.1](https://github.com/stevendejongnl/Hoard/compare/v1.47.0...v1.47.1) (2026-10-30)

### Bug Fixes

* **dashboard:** printer power is disabled when unreachable, and a power strip switch ([d30871b](https://github.com/stevendejongnl/Hoard/commit/d30871b7bbc5b90e025aafbfe39a9df9056f7ebb))

## [1.47.0](https://github.com/stevendejongnl/Hoard/compare/v1.46.2...v1.47.0) (2026-10-30)

### Features

* **dashboard:** the phone has the lists, print a file and the cost predictor ([fcc5b06](https://github.com/stevendejongnl/Hoard/commit/fcc5b06018f3c5e5a2d13606169da7c98babf5ac))
* **dashboard:** the phone has the power switches and the parameter sections ([ab7d660](https://github.com/stevendejongnl/Hoard/commit/ab7d6605a2e304eee4de718181fc508956367a98))
* **phone:** history filters and summary, add to project, project filament and file kind ([4a61efd](https://github.com/stevendejongnl/Hoard/commit/4a61efdcf8227319376797b54fa932a5f6007d0e))
* **phone:** search, camera buttons, status bar and readable file names ([403b4fd](https://github.com/stevendejongnl/Hoard/commit/403b4fdbd2ef6b5c85fc468e83a2cc7d1125ef87))
* **phone:** the project totals and the spool summary ([ff2df05](https://github.com/stevendejongnl/Hoard/commit/ff2df0592a7ff8594ebf5ca4ecdb2765f53838d0))

### Bug Fixes

* **dashboard:** the printer power asks before it switches off ([ce23eda](https://github.com/stevendejongnl/Hoard/commit/ce23eda8da2a2f5bd0785f9c225322513ecd01ae))

### Documentation

* the README says what the phone has, with new screenshots ([7c8193f](https://github.com/stevendejongnl/Hoard/commit/7c8193fb0f6d0a30452a885d08d8a6bdc2c73e33))

## [1.46.2](https://github.com/stevendejongnl/Hoard/compare/v1.46.1...v1.46.2) (2026-10-30)

### Bug Fixes

* **pwa:** make the app installable from Chrome on Android ([e758375](https://github.com/stevendejongnl/Hoard/commit/e75837557794ffdd1441c704b88955f92ecad8fe))
* **pwa:** notifications badge the status bar with a monochrome mark ([ebfafab](https://github.com/stevendejongnl/Hoard/commit/ebfafab00ab26f7acb131e90fecd856bf1f87f24))

## [1.46.1](https://github.com/stevendejongnl/Hoard/compare/v1.46.0...v1.46.1) (2026-10-29)

### Code Refactoring

* **core:** full names in the cache, enrichment, G-code and thumbnail modules ([4c93f7f](https://github.com/stevendejongnl/Hoard/commit/4c93f7f55755da5589acc5ca59ce490d0611b4a0))
* **db:** full names for the connection, cursors and loop variables ([3ed3b75](https://github.com/stevendejongnl/Hoard/commit/3ed3b7576e4160f889a82acb11b5eef2255ca821))
* **db:** the database is a Database object that is injected ([7a6dbc9](https://github.com/stevendejongnl/Hoard/commit/7a6dbc9389393ed607ebfa16e940b406800b8f8a))
* **main:** the app is built by create_app from the settings it is given ([781ab98](https://github.com/stevendejongnl/Hoard/commit/781ab9844a7b4c4231c9c249d014da2b4ac4192f))

## [1.46.0](https://github.com/stevendejongnl/Hoard/compare/v1.45.1...v1.46.0) (2026-10-28)

### Features

* **moonraker:** a short connect timeout and a breaker for a printer that is off ([c65080c](https://github.com/stevendejongnl/Hoard/commit/c65080c8a8b145a006dac894a9eb0ff2de1e1f9e))

### Bug Fixes

* **files:** render the STL thumbnail on a worker thread ([414c9b9](https://github.com/stevendejongnl/Hoard/commit/414c9b9a1fae43f93a665164957e5770bfa7208b))

### Performance Improvements

* **history:** ask InfluxDB only for the period of the prints on the page ([87c907c](https://github.com/stevendejongnl/Hoard/commit/87c907c30a021a4448c5563428c5aaa670bd58e5))

### Code Refactoring

* **backend:** the ha and sse modules get full names ([4a14fd9](https://github.com/stevendejongnl/Hoard/commit/4a14fd9b964ada41388aae2c440d5076c07cbd13))
* **cache:** inject the Redis client and the connect function ([579e4f4](https://github.com/stevendejongnl/Hoard/commit/579e4f4e091abf684dc3f6d4b34ebc4f8fc92b3c))
* **control:** inject Moonraker, Home Assistant and the HTTP client ([3a8d489](https://github.com/stevendejongnl/Hoard/commit/3a8d4895d0f73438954e2e78d9ab2cfe372673f5))
* **db:** split init_db and get_project into small named steps ([11a7d0e](https://github.com/stevendejongnl/Hoard/commit/11a7d0ee816dcd22034d5f4a185a863cbb447150))
* **enrichment:** split the site fetchers and inject the HTTP client factory ([2a8e030](https://github.com/stevendejongnl/Hoard/commit/2a8e03024e0f1bdc46eaa006aade638254ef7ae3))
* **files:** inject the collaborators and the thumbnail cache ([8fe920a](https://github.com/stevendejongnl/Hoard/commit/8fe920ab9a80749d0de39322fac7582baaab3e9e))
* **frontend:** full names in the link preview card ([925b716](https://github.com/stevendejongnl/Hoard/commit/925b716827dc6a627a6013004e0b978d1b0864ad))
* **gcode_meta:** read each header comment in its own small function ([58f7357](https://github.com/stevendejongnl/Hoard/commit/58f73577a1bd9925cbcf8173621d092c55f6b379))
* **gcode_thumbnail:** split the toolpath render into parse, project and draw steps ([53294c6](https://github.com/stevendejongnl/Hoard/commit/53294c6ddc554617415458b0a070e4557eb3749b))
* **ha:** split the statistics query and the energy sum, inject the websocket and HTTP clients ([9027263](https://github.com/stevendejongnl/Hoard/commit/90272636c40cf54ed1c2280f86998b5473020136))
* **history:** inject the collaborators and split the long route functions ([2463420](https://github.com/stevendejongnl/Hoard/commit/24634204069c998f8e2ea6422df71963bbdf8d5b))
* **influx:** the client takes settings and a connection, and the write line is built in small steps ([6969520](https://github.com/stevendejongnl/Hoard/commit/6969520c064b97035035daa68a5d465bf0394185))
* **main:** split the lifespan and the event stream into named functions ([055b4d0](https://github.com/stevendejongnl/Hoard/commit/055b4d0d73d84e02ed3c7df5f41744a9564425c5))
* **moonraker:** the client takes settings, HTTP client, websocket connect, sleep and clock through the constructor ([e14fa6c](https://github.com/stevendejongnl/Hoard/commit/e14fa6cf87dc6e7621aedcc4d622cdae8a75f5a4))
* **prints:** inject the collaborators and split the job stats ([047f285](https://github.com/stevendejongnl/Hoard/commit/047f285b300a237771370a9e918f52642edd8727))
* **projects:** inject the collaborators and share the print stats reading ([d9b9cdd](https://github.com/stevendejongnl/Hoard/commit/d9b9cdded398897de56bc7a8ba05d391757c5ef1))
* **push:** the push notifier takes the database, the sender and the settings through the constructor ([6a65805](https://github.com/stevendejongnl/Hoard/commit/6a65805639dfb3949897719698474e2a473ccb44))
* **recorder:** the print recorder takes its collaborators through the constructor ([1520aec](https://github.com/stevendejongnl/Hoard/commit/1520aec9c65022ede085581c0ea22d138540b151))
* **routes:** full names for the last short variables ([aff4547](https://github.com/stevendejongnl/Hoard/commit/aff4547d8ac2ab5faf92a8aaf83f605a630ae796))
* **routes:** inject the collaborators into chunks, predict and search ([723198d](https://github.com/stevendejongnl/Hoard/commit/723198dfaef5d044c76827dd5a580f705b61c327))
* **routes:** inject the collaborators into webcams, spools and push ([8b666a3](https://github.com/stevendejongnl/Hoard/commit/8b666a33049ba5f77fac58afdbbf62822c092683))
* **sse:** the printer state tracker and the pollers take their collaborators as arguments ([7656a23](https://github.com/stevendejongnl/Hoard/commit/7656a238e024f6912afb9fec430be2913e24dc1a))
* **thumbnail:** split the STL render into rotate, light, fit and draw steps ([8bfd04f](https://github.com/stevendejongnl/Hoard/commit/8bfd04fbf225dc8a3b5a3ddb138e2562208fe631))

## [1.45.1](https://github.com/stevendejongnl/Hoard/compare/v1.45.0...v1.45.1) (2026-10-28)

### Bug Fixes

* **history:** an unreachable printer is answered with 502 and shown as such ([17004f9](https://github.com/stevendejongnl/Hoard/commit/17004f9e69aa95d1a368119952521e0303f008ba))
* **phone:** small buttons and links get an invisible hit area of 44 px ([cefdee7](https://github.com/stevendejongnl/Hoard/commit/cefdee7eb20eaf5cf3fab64db097f214b31c78e2))

### Documentation

* the parity README lists the tap target check ([926ae86](https://github.com/stevendejongnl/Hoard/commit/926ae86ded70edc4831118c60d77cf46ddcb8a42))

## [1.45.0](https://github.com/stevendejongnl/Hoard/compare/v1.44.0...v1.45.0) (2026-10-28)

### Features

* **camera:** the last frame stays visible while the stream is stalled, and the stream goes back to live ([afb73c9](https://github.com/stevendejongnl/Hoard/commit/afb73c989ea55aceaeb84808af07265bfc6288dc))

### Documentation

* the README says a G-code file can be printed from a project ([fb447de](https://github.com/stevendejongnl/Hoard/commit/fb447de4ea0a70961f2bc5758e501b652f2f47a6))

## [1.44.0](https://github.com/stevendejongnl/Hoard/compare/v1.43.0...v1.44.0) (2026-10-28)

### Features

* **projects:** a Print button on each G-code file, with a confirmation ([3f182d9](https://github.com/stevendejongnl/Hoard/commit/3f182d9a85d11d3cc715d45e81f51c24040dffda))
* **spools:** the form takes a total price and calculates the cost per gram ([9df76f6](https://github.com/stevendejongnl/Hoard/commit/9df76f69eb62d88989d564330ffbb5c54e0e2b51))

### Bug Fixes

* **projects:** the Print button sits to the right on a phone, references follow the boards ([e213f0e](https://github.com/stevendejongnl/Hoard/commit/e213f0e2ef0d4e99d5622a6289e84a332ff79bce))
* **webcams:** the camera stream is relayed as whole frames, newest first ([af989b8](https://github.com/stevendejongnl/Hoard/commit/af989b8cb414030aec3f7761928e825cf3093e29))

## [1.43.0](https://github.com/stevendejongnl/Hoard/compare/v1.42.1...v1.43.0) (2026-10-28)

### Features

* **mcp:** an MCP server at /mcp with a tool for every operation of the API, bearer tokens and scopes ([b4af72b](https://github.com/stevendejongnl/Hoard/commit/b4af72b3d0c43aed24b0f34225b4a463bb3bae6f))

### Documentation

* the README points to the MCP server in the wiki ([9acdc2b](https://github.com/stevendejongnl/Hoard/commit/9acdc2bef8b6f99a96076d95f6b34c5b8d34ea75))

## [1.42.1](https://github.com/stevendejongnl/Hoard/compare/v1.42.0...v1.42.1) (2026-10-28)

### Code Refactoring

* **link-preview-card:** inject the timers, the opener and the outside click target, and drop the underscore names ([0ad002c](https://github.com/stevendejongnl/Hoard/commit/0ad002c3e40306ffacc7e3c0922e48b8f54e5be2))
* **notifications:** take the browser and the server as an injected environment ([926e80f](https://github.com/stevendejongnl/Hoard/commit/926e80fbe45ea6f7370452dd06b272fedf4dc62d))
* **router:** take the browser as an injected environment, and stop the history listener with the listener ([12378e7](https://github.com/stevendejongnl/Hoard/commit/12378e7cbdeb66ee0b5e5606a94461ac0082abde))

## [1.42.0](https://github.com/stevendejongnl/Hoard/compare/v1.41.0...v1.42.0) (2026-10-28)

### Features

* **nfc:** read an OpenPrintTag, the tag format of Prusament ([892c9f5](https://github.com/stevendejongnl/Hoard/commit/892c9f5781beb9df34d144f001403e5e639ce1a4))
* **nfc:** read an OpenSpool tag, and one reader over all the tag formats ([3a40d1c](https://github.com/stevendejongnl/Hoard/commit/3a40d1cfd61ad7148afe3c8e10838f9984d9f16e))
* **nfc:** read the CBOR data of a tag ([b2446f1](https://github.com/stevendejongnl/Hoard/commit/b2446f1e612c552869ed335b2744950680790537))
* **nfc:** the reader hands over the records of the tag with its id ([fd30829](https://github.com/stevendejongnl/Hoard/commit/fd308295471f79a307ce09fd9d8156b59bf83ca7))
* **spools:** a scanned tag that carries a spool fills in a new spool ([80454ba](https://github.com/stevendejongnl/Hoard/commit/80454baf19bf4771f559bf3e374bf3fed4148f6d))

### Documentation

* the tag formats that Hoard reads ([5153aa4](https://github.com/stevendejongnl/Hoard/commit/5153aa4af9e294a48737de7a85b5aeb058d0326c))

## [1.41.0](https://github.com/stevendejongnl/Hoard/compare/v1.40.1...v1.41.0) (2026-10-28)

### Features

* **dashboard:** toggles for the configured switches, with a question before one is turned off ([658dbb3](https://github.com/stevendejongnl/Hoard/commit/658dbb3f9000c3f1009b560cd73429e7301c2ba4))
* **switches:** control more Home Assistant switches, configured by label and entity ([dcbec9a](https://github.com/stevendejongnl/Hoard/commit/dcbec9a1067bee7f15fe76bb23ef0e82f50ac3e8))

### Bug Fixes

* **k8s:** the energy comes from the feed plug, the only sensor with statistics left ([a5581ce](https://github.com/stevendejongnl/Hoard/commit/a5581ce14028a2e4ec1a2416032236d5cbc889a7))
* **k8s:** the sensors and the switch are the entities that Home Assistant has now ([c4477e2](https://github.com/stevendejongnl/Hoard/commit/c4477e2ebe8914e1695a255019f737fa5e190b8f))

## [1.40.1](https://github.com/stevendejongnl/Hoard/compare/v1.40.0...v1.40.1) (2026-10-28)

### Bug Fixes

* **influx:** queries run on a worker thread, so a slow one no longer freezes the server ([316f4b8](https://github.com/stevendejongnl/Hoard/commit/316f4b88f32c0a9901d6d1a298f8ceb1da02609f))

## [1.40.0](https://github.com/stevendejongnl/Hoard/compare/v1.39.4...v1.40.0) (2026-10-28)

### Features

* **config:** the Home Assistant entities are settings, and the Nord Pool backfill is gone ([50ce78d](https://github.com/stevendejongnl/Hoard/commit/50ce78d976a1f61a62dbe97d923fa7f57b049172))

## [1.39.4](https://github.com/stevendejongnl/Hoard/compare/v1.39.3...v1.39.4) (2026-10-28)

### Bug Fixes

* **dashboard:** the lists say they are loading or failed, and keep the print action ([75a604a](https://github.com/stevendejongnl/Hoard/commit/75a604afb30d29cab0712ac38d65c85a0c0c76c1))
* **projects:** the page says it is loading, and that loading failed ([baecab1](https://github.com/stevendejongnl/Hoard/commit/baecab1c525020755e4f502d40c97001d72f30b7))

## [1.39.3](https://github.com/stevendejongnl/Hoard/compare/v1.39.2...v1.39.3) (2026-10-28)

### Bug Fixes

* **k8s:** the data volume is pinned to worker-pve2, where the data is ([09f1046](https://github.com/stevendejongnl/Hoard/commit/09f10464f626f410bd685f3a6a4661c172ae93ef))

## [1.39.2](https://github.com/stevendejongnl/Hoard/compare/v1.39.1...v1.39.2) (2026-10-28)

### Bug Fixes

* **config:** uploaded project files go next to the database, so they survive a restart ([e6776aa](https://github.com/stevendejongnl/Hoard/commit/e6776aaada1fa42289551566d569b806a57191c0))

## [1.39.1](https://github.com/stevendejongnl/Hoard/compare/v1.39.0...v1.39.1) (2026-10-28)

### Code Refactoring

* rename the app internals from printer to Hoard ([5077e6c](https://github.com/stevendejongnl/Hoard/commit/5077e6c2df4e843d80c7ecd1859171dfaa8e91e1))

## [1.39.0](https://github.com/stevendejongnl/Hoard/compare/v1.38.0...v1.39.0) (2026-10-28)

### Features

* **parity:** a script takes the README screenshots from the sample data ([05c8c20](https://github.com/stevendejongnl/Hoard/commit/05c8c20a70b3e96973087a1eeeb9a34a279e5f0e))

### Documentation

* README with screenshots, license, and a clean tree ([414bf3a](https://github.com/stevendejongnl/Hoard/commit/414bf3a879ab48ef6fee3405031c6b4d2cc998f7))

## [1.38.0](https://github.com/stevendejongnl/Hoard/compare/v1.37.0...v1.38.0) (2026-10-28)

### Features

* **bottom-tabs:** the phone tab bar with icons, shown only at phone width ([07c9dd6](https://github.com/stevendejongnl/Hoard/commit/07c9dd6d66119c0385faadf4d3bd43ebf7add30e))
* **brand:** installed app icons rendered from the Hoard mark, with a separate maskable icon ([1ce982f](https://github.com/stevendejongnl/Hoard/commit/1ce982f2059d9fad1a4fb260fd6278b5d7e016e0))
* **brand:** name the installed app, page and notifications Hoard ([d527e67](https://github.com/stevendejongnl/Hoard/commit/d527e672d34917e9a7c45f4490cff2e8b64ab384))
* **dashboard:** camera panel with stream, fallback and buttons ([19c2ce4](https://github.com/stevendejongnl/Hoard/commit/19c2ce4f012c0522ffda4165a6d5a6843d2459ea))
* **dashboard:** collapsible cost predictor ([f796e31](https://github.com/stevendejongnl/Hoard/commit/f796e3190787e465f217d9fb15e978047a9b60ae))
* **dashboard:** dashboard page composes the panels for desktop and phone ([7c32cb7](https://github.com/stevendejongnl/Hoard/commit/7c32cb7fc799d34ffdb1303362dcfcc9a63b5a07))
* **dashboard:** dashboard styles, page wired into the app, and its parity fixtures ([f8786d9](https://github.com/stevendejongnl/Hoard/commit/f8786d9302efa5aa63b31aed843a6b90c48b5c12))
* **dashboard:** lists panel with recent prints and spools tabs ([22322b4](https://github.com/stevendejongnl/Hoard/commit/22322b45723cb165a58fbf2969f2470b0bdf09b9))
* **dashboard:** parameter panel with print job, temperatures, power and Raspberry Pi ([8404ba1](https://github.com/stevendejongnl/Hoard/commit/8404ba139f358a8570ffbdecc1592e62c777819e))
* **dashboard:** phone print summary and temperature section ([e442689](https://github.com/stevendejongnl/Hoard/commit/e44268994008993431af3abf744e6dda9238d663))
* **dashboard:** print job metrics and temperature status ([6fd84e9](https://github.com/stevendejongnl/Hoard/commit/6fd84e97444ce8e926e63d94528bc952e620dcb9))
* **dashboard:** print timeline ([3020f19](https://github.com/stevendejongnl/Hoard/commit/3020f198ed87c0026385f123396902c2369bcd0f))
* **dashboard:** temperature chart component with history refresh ([8b2a5f7](https://github.com/stevendejongnl/Hoard/commit/8b2a5f7680529751a33852ebb934d1274ea164a7))
* **dashboard:** temperature chart geometry ([88a159a](https://github.com/stevendejongnl/Hoard/commit/88a159a90ddb8d8d32ff256d0cc429fc67c8adc3))
* **favicon:** use the Hoard mark as an SVG favicon instead of the printer emoji ([ff7b3b7](https://github.com/stevendejongnl/Hoard/commit/ff7b3b7e79a09855cb017229570b9be7b6500ab2))
* **files:** file browser dialog as a table with search, upload and select ([e0231d3](https://github.com/stevendejongnl/Hoard/commit/e0231d38f32f4d0e1e89b130c4c8ff9cb2fcb2cb))
* **files:** file browser dialog at pixel parity, starting with the predictor's file selected ([c6cb781](https://github.com/stevendejongnl/Hoard/commit/c6cb781657b4aecd3b343c11bbe52543f3eb5496))
* **files:** the file browser opens from the cost predictor menu and the empty prints list ([9f647ac](https://github.com/stevendejongnl/Hoard/commit/9f647ac1633c260072478f838002968b4784e26f))
* **history:** desktop history screen at pixel parity, with the design's chosen print ([7069fa1](https://github.com/stevendejongnl/Hoard/commit/7069fa17a19552ebfe31b40c78c123f69e4e5bb3))
* **history:** format, filter and sort the print list ([829c287](https://github.com/stevendejongnl/Hoard/commit/829c2878a1ef4bfe6250993bea5b91492bea8f99))
* **history:** phone history screen at pixel parity, with class names that stay in the page ([7cb806e](https://github.com/stevendejongnl/Hoard/commit/7cb806e943c1775175f1500b00069b9f25116b89))
* **history:** short print date without the year ([756fea7](https://github.com/stevendejongnl/Hoard/commit/756fea7694bb219b35e3b6f3fa4b94108d4564a6))
* **history:** three panel history page with filters, selected print and load more ([3c24d3f](https://github.com/stevendejongnl/Hoard/commit/3c24d3fc813e53a5049de9cfda4ecb7f2e6c824e))
* **icons:** the design's icon set as decorative inline SVG with full names ([ae73db7](https://github.com/stevendejongnl/Hoard/commit/ae73db7cfe9bef7f7ce2fca88f810393e8037616))
* **logo:** render the Hoard mark with a small variant and unique layer-line masks ([3490609](https://github.com/stevendejongnl/Hoard/commit/349060979a8a4d0ab142fdad7d8b0aee5c75760b))
* **markdown-editor:** notes panel with edit, save, cancel and a visible save failure ([d1f7008](https://github.com/stevendejongnl/Hoard/commit/d1f700803071ad9f5a02617c8df20f09fc4b37c8))
* **navigation:** map routes to sections and follow links without reloading ([3784fa6](https://github.com/stevendejongnl/Hoard/commit/3784fa64116ad017a2235966a9df9f22a1d7635d))
* **nfc:** read the next tag with Web NFC ([3233600](https://github.com/stevendejongnl/Hoard/commit/3233600fd98a32dbd2cb77f8b1ec00e4340e8846))
* **nfc:** scan a spool tag, and link or unlink it on the spools screen ([8faa119](https://github.com/stevendejongnl/Hoard/commit/8faa119a5a451a4c827fd1579aab4404fe0d2393))
* **nfc:** spools can be linked to a tag and found by it ([d645e31](https://github.com/stevendejongnl/Hoard/commit/d645e31d776fd35d63c124476d537b2ca4a63558))
* **parity:** compare screenshots with references using a channel tolerance and a share limit ([0255f43](https://github.com/stevendejongnl/Hoard/commit/0255f4364ac7d05818f058abe30a57359e726bf6))
* **parity:** fixtures for the print detail, search and file browser screens ([f939d47](https://github.com/stevendejongnl/Hoard/commit/f939d47911bb46eeb45ae5ae28d0ee893c45d841))
* **parity:** mock backend serving the design's data over JSON and server-sent events ([df1fa42](https://github.com/stevendejongnl/Hoard/commit/df1fa4246d80a0256567bbee8f4cb0cd65744fa5))
* **parity:** read the backend and app ports from the environment ([6660612](https://github.com/stevendejongnl/Hoard/commit/6660612d88d3b646162e2f409cdb389c6d953bca))
* **parity:** run every screen against the design and report how far it is ([39f6fa3](https://github.com/stevendejongnl/Hoard/commit/39f6fa3893a9c1f77aedd70921c04f8e5c89cac1))
* **parity:** the bell is a measured screen on the desktop and the phone header ([23246c2](https://github.com/stevendejongnl/Hoard/commit/23246c2e208bf255b1e7c1e52fe59d760b5e7622))
* **parity:** the mock backend answers paged lists by limit and offset ([9aee493](https://github.com/stevendejongnl/Hoard/commit/9aee493adff884914029ba435c41629e0bb7ebc8))
* **print-detail:** print detail at pixel parity, with Hoard styled photos ([a80b7e6](https://github.com/stevendejongnl/Hoard/commit/a80b7e69e8f6cd72a45bf7967d635239ba4caf65))
* **print-detail:** three panel print detail with facts, slicer info, photos, notes and cost ([341e17e](https://github.com/stevendejongnl/Hoard/commit/341e17ec8cdfd1ad2358c1666aa2291cf4593fe8))
* **printer-app:** top bar, page, status bar and phone tabs wired to the route and printer state ([4167109](https://github.com/stevendejongnl/Hoard/commit/4167109c10598c83e073ca8f00cfdf063468e46e))
* **print:** print dialog at pixel parity ([ec355c4](https://github.com/stevendejongnl/Hoard/commit/ec355c4626f4bb5adbc8e99c4fde6ef623eb9a93))
* **print:** print dialog with a confirm step and the steps to get the printer ready ([8f1e099](https://github.com/stevendejongnl/Hoard/commit/8f1e0998679ebe8f1da20e7d9d08743b7441c7fc))
* **project-detail-page:** totals, notes, links, files and prints panels, delete with confirmation, desktop and phone ([25c6f44](https://github.com/stevendejongnl/Hoard/commit/25c6f44d205dee1b4b29a6f745916a27433abfa0))
* **project-files-section:** files panel with G-code picker, model upload and remove ([9ea0e2e](https://github.com/stevendejongnl/Hoard/commit/9ea0e2e8c6f3e3f7f19a8040a368625ebd11f1c3))
* **project-prints-panel:** prints of a project with a picker to add or remove prints from history ([c65a876](https://github.com/stevendejongnl/Hoard/commit/c65a87691737e0f461d526c82632df1efc719e0f))
* **projects-page:** search, sort, totals, cards and new project, desktop and phone ([6c9561b](https://github.com/stevendejongnl/Hoard/commit/6c9561b0431d97e1feacb3f7f4e68bb8143d1a57))
* **projects:** sort, filter, totals and formatting of the project list ([1a4efa7](https://github.com/stevendejongnl/Hoard/commit/1a4efa760c7ca2b8b512d4e243396d6c681f2d76))
* **push:** the print notification bell in the top bar ([a34bb42](https://github.com/stevendejongnl/Hoard/commit/a34bb42b48e7ce6f0f27fe1cf9f6e751c89ca62a))
* **search:** command palette with grouped results, keyboard and scopes ([f55e1c3](https://github.com/stevendejongnl/Hoard/commit/f55e1c3ff59af3aae47d977d2d8a905663614db1))
* **search:** search palette at pixel parity ([839a735](https://github.com/stevendejongnl/Hoard/commit/839a73501a188c2465fa9ffda03e1faf70a524f9))
* **spools-page:** spools screen from the design, desktop and phone ([0d4a71d](https://github.com/stevendejongnl/Hoard/commit/0d4a71d8c513feb7c14a56d5e727d5a04e9db6cb))
* **spools:** filtering, summary, labels and form parsing ([46a8d1f](https://github.com/stevendejongnl/Hoard/commit/46a8d1f649bd9c586aeb4685e45c355e1a7d70ad))
* **spools:** spool sheet board shows the full sheet, at pixel parity ([1fb3e2e](https://github.com/stevendejongnl/Hoard/commit/1fb3e2e9d8e83b276c34e3531d1daa528267927b))
* **spools:** the phone edit form is a bottom sheet over a dimmed list ([2399931](https://github.com/stevendejongnl/Hoard/commit/2399931e6b4a31d7984e88d0f0230345ef59358a))
* **status-bar:** accent picker opened from the version text ([ccd8747](https://github.com/stevendejongnl/Hoard/commit/ccd8747159917adccc083ea0b26877e0c3870886))
* **status-bar:** connection, Klipper state, freshness and version along the bottom edge ([d5a60ea](https://github.com/stevendejongnl/Hoard/commit/d5a60ead02332ead32667b05f510086ffd1e2055))
* **stream:** expose connection status and reconnect through an injected event source ([2af0b07](https://github.com/stevendejongnl/Hoard/commit/2af0b0715b73daff811902271b12b46f6b3189fc))
* **styles:** design tokens, shared component styles, bundled fonts and accent restore ([9041ed2](https://github.com/stevendejongnl/Hoard/commit/9041ed2a5173ef76299c7e5090cb21312aa6053b))
* **temperatures:** history endpoint from Moonraker's temperature store ([0fcaaea](https://github.com/stevendejongnl/Hoard/commit/0fcaaea651d24f9398da19344b9aab644a5e91b9))
* **theme:** apply, store and restore the accent color through injected storage and root element ([bc55201](https://github.com/stevendejongnl/Hoard/commit/bc5520176a4728e13b663f07cdf2085ecf9e6869))
* **theme:** derive accent text color and selection tint with full names and small functions ([7049aaf](https://github.com/stevendejongnl/Hoard/commit/7049aaf016e6a7be6e9b525084502bc139866997))
* **theme:** normalize accent hex input ([51e6998](https://github.com/stevendejongnl/Hoard/commit/51e69982cfe94dd2970b875799d147ac6baa1045))
* **top-navigation:** always-visible emergency stop that asks first and reports failures ([e261e67](https://github.com/stevendejongnl/Hoard/commit/e261e67ab75ce3e7ecd1b94d4f3175ab60142188))
* **top-navigation:** brand and tabs with the current page, styled from the design ([cf653cb](https://github.com/stevendejongnl/Hoard/commit/cf653cbb0848f90312c22e605cb48e48c75c9312))
* **top-navigation:** phone header with page title and back link, and a search button ([c285bd0](https://github.com/stevendejongnl/Hoard/commit/c285bd06ba40ff55e65cfe64b2882e709c8ae6e9))
* **top-navigation:** show the printer state as a badge while printing, paused or in error ([c0205a2](https://github.com/stevendejongnl/Hoard/commit/c0205a2c0c1b2e5fad8bbc4ba28584cf168c8757))

### Bug Fixes

* **brand:** read the public files relative to the project in the brand metadata test ([a280b24](https://github.com/stevendejongnl/Hoard/commit/a280b24927a66c410716c131aadca91c5726d8f5))
* **chart:** only a quarter value is an exact tie; total label colour on the dashboard ([a596c9a](https://github.com/stevendejongnl/Hoard/commit/a596c9a238b254c4b7e18a461e862b99b7dd34cc))
* **chart:** round ties like the design and feed the chart the design's own series ([723e622](https://github.com/stevendejongnl/Hoard/commit/723e62232f8e8adc4d9aadf4147be9c958507875))
* **chart:** the x of a point is computed like the design computes it ([b7fee66](https://github.com/stevendejongnl/Hoard/commit/b7fee6649a890b2691dff3622d3fd08e60c12591))
* **config:** ignore unrelated values in the env file ([7fd302a](https://github.com/stevendejongnl/Hoard/commit/7fd302a93ddd955cc790181abf636033272c93b3))
* **dashboard:** dashboard screens at pixel parity, with the parity clock fixed in UTC ([1371be5](https://github.com/stevendejongnl/Hoard/commit/1371be59b3f89358b051b2b47ebd23c2beb5692d))
* **dashboard:** phone header edge and stop icon match the design ([59acfc3](https://github.com/stevendejongnl/Hoard/commit/59acfc3aa31dc9c387735daf858c35d149242c3d))
* **design:** delete icon, file search placeholder and a mouse that stays out of the screens ([a6568d4](https://github.com/stevendejongnl/Hoard/commit/a6568d414c6439e5ec50b3ad29b6e27daa31a1af))
* **design:** predicted filament unit, print back button and dashboard title match the design ([60e3a88](https://github.com/stevendejongnl/Hoard/commit/60e3a88950a43a961a418aae35c4a0deeefcefa7))
* **history:** the selected print's spool sits on one flex line ([2420e65](https://github.com/stevendejongnl/Hoard/commit/2420e652981ae20244ea87233e4e09b1408650b4))
* **parity:** the print ready board's third backdrop row is the helicopter blade ([9b9b926](https://github.com/stevendejongnl/Hoard/commit/9b9b926f1d4cd3fcfc4b171ca8d44c87e883f9dd))
* **parity:** the temperature series satisfies both the desktop and the phone chart ([efd268c](https://github.com/stevendejongnl/Hoard/commit/efd268c3cbaf02f9ecb85bc97fe3d5f651327d26))
* **parity:** zero pixels may differ; history search icon and phone close icon match ([39b8235](https://github.com/stevendejongnl/Hoard/commit/39b823580ebd724ce31a9c1697653ba6877b2ad4))
* **phone:** project title gap, file buttons and assign link match the design ([206b6de](https://github.com/stevendejongnl/Hoard/commit/206b6de551cb0e4ee44c9cab9417a96f13201857))
* **release:** point semantic-release at the renamed Hoard repository ([448a580](https://github.com/stevendejongnl/Hoard/commit/448a5807407551f67b0f169fbb1c2b50ac8e9e73))
* **search:** the palette element takes no room in the top bar ([5e2dbe9](https://github.com/stevendejongnl/Hoard/commit/5e2dbe977169da6421824275d558f541717dbc87))
* **spools:** empty field units take room on the phone sheet only ([a0f9ec6](https://github.com/stevendejongnl/Hoard/commit/a0f9ec6ca59def382b94cc042c5f2491ea9d45f7))
* **spools:** phone filter row padding matches the design again ([1f870f3](https://github.com/stevendejongnl/Hoard/commit/1f870f30425e1ffe2b7e8d1a3dfa67039f3f0cd4))
* **spools:** phone sheet fields, notes box and edit button match the design ([4e05183](https://github.com/stevendejongnl/Hoard/commit/4e051831179832ea704a7c7f9fd61716b0d5276a))
* **status-bar:** hide the status bar on phone again after the accent picker styles ([9c2d11a](https://github.com/stevendejongnl/Hoard/commit/9c2d11a98639ea5a5b69d543906ac4ee14259bbf))
* **styles:** buttons reset letter spacing like a button element ([c637c95](https://github.com/stevendejongnl/Hoard/commit/c637c95df2fe75aca44994c792a73d641d0cd4e9))
* **styles:** buttons size with their border and spool inputs stay on their page ([a99932d](https://github.com/stevendejongnl/Hoard/commit/a99932d4a438bcb57593e5353e64a55045fdee96))
* **styles:** history search field and print detail units stay true to the design ([704da74](https://github.com/stevendejongnl/Hoard/commit/704da7472034bd0171e1ffa0a8da93788554b14b))
* **top-navigation:** match the design's icon sizes and phone title color ([8efdb82](https://github.com/stevendejongnl/Hoard/commit/8efdb82f8d9605ae0252328c01ee3b6fa8f65348))

### Code Refactoring

* **frontend:** names without abbreviations, lint warnings 79 to 0 ([6f40455](https://github.com/stevendejongnl/Hoard/commit/6f40455ed4fbe151b10916ba7b091cbf4562396a))
* **frontend:** short functions without nesting; limits depth 2, callbacks 1, 30 lines ([1f1102e](https://github.com/stevendejongnl/Hoard/commit/1f1102ea30e60c8f3405589cb292a954d9077c55))

### Documentation

* **design:** the top bar board shows the notification bell ([0f625a5](https://github.com/stevendejongnl/Hoard/commit/0f625a503d35fed626dd257718219e233ae737e6))

## [1.37.0](https://github.com/stevendejongnl/printer/compare/v1.36.3...v1.37.0) (2026-08-28)

### Features

* add installable PWA support with push notifications ([da063b5](https://github.com/stevendejongnl/printer/commit/da063b5c77b66452d49f2c10714a40d4a70513e5))

### Bug Fixes

* redraw PWA icon as an actual 3D printer, pin release-notes-generator dep ([faf1afc](https://github.com/stevendejongnl/printer/commit/faf1afc252d37ec9b494598a054e6cd762eb81b4))

## [1.36.3](https://github.com/stevendejongnl/printer/compare/v1.36.2...v1.36.3) (2026-06-16)

### Bug Fixes

* **link-preview-card:** popup intercept blocks open-btn on mobile ([d3e3813](https://github.com/stevendejongnl/printer/commit/d3e3813a57b98888b36f41dc8cee5ec90ae2dabc))

## [1.36.2](https://github.com/stevendejongnl/printer/compare/v1.36.1...v1.36.2) (2026-06-16)

### Bug Fixes

* **link-preview-card:** open link btn on mobile closes popup instead of navigating ([27cc3a6](https://github.com/stevendejongnl/printer/commit/27cc3a641ae931f2aa3c2a86eb2afa1f7bfd0434))

## [1.36.1](https://github.com/stevendejongnl/printer/compare/v1.36.0...v1.36.1) (2026-06-16)

### Bug Fixes

* **db:** enable WAL mode and 5s busy_timeout to fix concurrent lock errors ([4f555c5](https://github.com/stevendejongnl/printer/commit/4f555c5566232d23c4e55b1b3c8fa627a58f5f04))

## [1.36.0](https://github.com/stevendejongnl/printer/compare/v1.35.0...v1.36.0) (2026-06-16)

### Features

* **k8s:** add Redis deployment and wire REDIS_URL into printer ([2f085c5](https://github.com/stevendejongnl/printer/commit/2f085c5af4167134477f9bea31bedc63bac874e8))

### Bug Fixes

* **cache:** fix 6 correctness bugs found in code review ([370202f](https://github.com/stevendejongnl/printer/commit/370202fdf8283c60a562dcefd807f4ab019e6217))

## [1.35.0](https://github.com/stevendejongnl/printer/compare/v1.34.3...v1.35.0) (2026-06-16)

### Features

* **cache:** add Redis cache module with get_or_set and invalidation ([6137935](https://github.com/stevendejongnl/printer/commit/613793591962d13d9a7bd62b9ddb6b94ff7bdf98))
* **cache:** cache /api/history with TTL-by-offset strategy ([e6e2d52](https://github.com/stevendejongnl/printer/commit/e6e2d5281c857453f65b749cd826c9a6a7498469))
* **cache:** cache /api/prints/{job_id} with 1h TTL ([9928dd0](https://github.com/stevendejongnl/printer/commit/9928dd06d71eaf842263f023ed0374569f5f4566))
* **cache:** cache /api/projects with 5min TTL and mutation invalidation ([5364756](https://github.com/stevendejongnl/printer/commit/5364756c405b67d92ec1b9fda10e91b2401705e5))
* **cache:** cache /api/spools with 30min TTL and mutation invalidation ([bd8c7c2](https://github.com/stevendejongnl/printer/commit/bd8c7c2c10dfe17b9f92854d11879f8f0cfbdf92))
* **cache:** init Redis in lifespan, invalidate history on print-end ([5da946e](https://github.com/stevendejongnl/printer/commit/5da946e68c9eff34a0f004372990c08570f8adfd))
* **config:** add REDIS_URL setting ([ef1f201](https://github.com/stevendejongnl/printer/commit/ef1f2017e3450df29979b5b8087624b5896af3a1))

### Bug Fixes

* **cache:** fire-and-forget history invalidation in WS handler ([d0244e8](https://github.com/stevendejongnl/printer/commit/d0244e86cf10074d4168ccd7d247327e4b892019))
* **cache:** guard spool invalidation on empty PATCH body ([b454c2f](https://github.com/stevendejongnl/printer/commit/b454c2f8c96007b689438f6a51dfa736817cc62c))
* **cache:** invalidate project cache after enrich_link cover update ([05cec29](https://github.com/stevendejongnl/printer/commit/05cec2976ba14ed0cf324340b1da0acda7e98e8b))
* **cache:** skip invalidation on empty PATCH body in update_print ([2c3decd](https://github.com/stevendejongnl/printer/commit/2c3decde0fe7ad3d9395c1185bc157f5c62946c5))
* **cache:** use SCAN instead of KEYS, fix test mock types ([2ed48c3](https://github.com/stevendejongnl/printer/commit/2ed48c371b52535ce97b71fb3b3b094bd66efab1))

### Documentation

* add Redis caching design spec ([5523c28](https://github.com/stevendejongnl/printer/commit/5523c28fc58d75ab6e50affd512d10f619b232da))
* add Redis caching implementation plan ([03c3729](https://github.com/stevendejongnl/printer/commit/03c37296c27b75f2aabbfadb222097172208f190))

## [1.34.3](https://github.com/stevendejongnl/printer/compare/v1.34.2...v1.34.3) (2026-06-07)

### Bug Fixes

* **data:** fix webcam misattribution, stale project stats, and orphaned cover links ([00178e8](https://github.com/stevendejongnl/printer/commit/00178e812affdf05cbefc2e2760084a06e6a47d5))

## [1.34.2](https://github.com/stevendejongnl/printer/compare/v1.34.1...v1.34.2) (2026-06-07)

### Bug Fixes

* **prints:** include project info in print detail response ([a269ef9](https://github.com/stevendejongnl/printer/commit/a269ef9e5cf9df8357208fb1ad42719a1f71dda1))

## [1.34.1](https://github.com/stevendejongnl/printer/compare/v1.34.0...v1.34.1) (2026-06-07)

### Bug Fixes

* **recorder:** use moonraker filament_used in reconcile zero-cost check ([5437bde](https://github.com/stevendejongnl/printer/commit/5437bde6dba6562468f7bde622ae47419ba83d3e))

## [1.34.0](https://github.com/stevendejongnl/printer/compare/v1.33.1...v1.34.0) (2026-06-07)

### Features

* **ui:** add recalculate cost button on print detail page ([9a96a34](https://github.com/stevendejongnl/printer/commit/9a96a3438b0138a80126d537525a6a8036ea964b))

## [1.33.1](https://github.com/stevendejongnl/printer/compare/v1.33.0...v1.33.1) (2026-06-07)

### Bug Fixes

* **ui:** remove tags from src — fix history page URL pagination ([1cf8c98](https://github.com/stevendejongnl/printer/commit/1cf8c98497334f6f18e4371673b59e8fd3b2a352))

## [1.33.0](https://github.com/stevendejongnl/printer/compare/v1.32.0...v1.33.0) (2026-06-07)

### Features

* **prints:** remove tags — drop column migration + clean API/DB ([c7849af](https://github.com/stevendejongnl/printer/commit/c7849af274f6af5d18d12987d56b50dae89287c6))

## [1.32.0](https://github.com/stevendejongnl/printer/compare/v1.31.0...v1.32.0) (2026-06-07)

### Features

* **ui:** make print settings and slicer info read-only, add tag remove button ([5b9aed2](https://github.com/stevendejongnl/printer/commit/5b9aed2ba490915ab20c81e200bbbaf78eee3595))

## [1.31.0](https://github.com/stevendejongnl/printer/compare/v1.30.1...v1.31.0) (2026-06-07)

### Features

* **gcode-meta:** parse gcode header for slicer info, add old Cura M-code temp support ([044047a](https://github.com/stevendejongnl/printer/commit/044047a474093eee443ffbde831699e8a9fce4d5))

## [1.30.1](https://github.com/stevendejongnl/printer/compare/v1.30.0...v1.30.1) (2026-06-06)

### Bug Fixes

* auto-stage prettier fixes in pre-commit hook ([ec57112](https://github.com/stevendejongnl/printer/commit/ec5711250dd03e1171e7516a4c6cfcc9f8c8e874))

## [1.30.0](https://github.com/stevendejongnl/printer/compare/v1.29.0...v1.30.0) (2026-06-06)

### Features

* add cost breakdown to print detail page, remove printer field ([dad5c0f](https://github.com/stevendejongnl/printer/commit/dad5c0f65621583d2e56b4ba700dd44476f82e8b))
* add gcode metadata extraction module ([daa6fd3](https://github.com/stevendejongnl/printer/commit/daa6fd3502ae9cbce72c8f12cd76b05b3438a8ac))
* add gcode_meta column to print_jobs ([cd406c5](https://github.com/stevendejongnl/printer/commit/cd406c5308c5ee9b73140ae433ce2636b8586a86))
* display gcode metadata on print detail page ([35be64d](https://github.com/stevendejongnl/printer/commit/35be64d10aef85b602774d470188244874c65478))
* extract gcode metadata at job completion ([0b75d9c](https://github.com/stevendejongnl/printer/commit/0b75d9c016b9a30186c43ab6ecc2d3d892428e54))
* lazy gcode metadata extraction on first print detail view ([b74ae0f](https://github.com/stevendejongnl/printer/commit/b74ae0f314d05a1d34ba7feb4a328d5ea6f0a9a8))

### Bug Fixes

* prettier formatting on print-detail-page ([54ed6c5](https://github.com/stevendejongnl/printer/commit/54ed6c59b29655218e000725c0227122244c8de7))
* prints PATCH accepts list for tags and dict for settings, deserialize JSON from DB ([7c8d36b](https://github.com/stevendejongnl/printer/commit/7c8d36b73682ea620c19022a539f7019cf41897f))
* robust empty check and url validation in gcode meta renderer ([62e8734](https://github.com/stevendejongnl/printer/commit/62e8734c2f7a4fc1f9527168660ba14b6d9d4c07))
* skip empty list values in map_moonraker_meta, add empty list test ([e3dcd6d](https://github.com/stevendejongnl/printer/commit/e3dcd6d2381c58284a79c653b5c7ba3ce0623494))
* store empty gcode_meta to prevent re-extraction, move moonraker import to module level ([00ece8f](https://github.com/stevendejongnl/printer/commit/00ece8fe338d887e6c1b8d808b4bd79a844c50c7))

### Documentation

* add gcode metadata design spec with Cura setup instructions ([6f2f57b](https://github.com/stevendejongnl/printer/commit/6f2f57bc87c16d50277d2ee8e1ae7afc9c68a35f))

## [1.29.0](https://github.com/stevendejongnl/printer/compare/v1.28.1...v1.29.0) (2026-06-06)

### Features

* add print job detail pages at /prints/:job_id ([7c09964](https://github.com/stevendejongnl/printer/commit/7c099643073ba51fd4f3dba78065372395acfbeb))

### Documentation

* add print detail pages design spec ([8a948dc](https://github.com/stevendejongnl/printer/commit/8a948dc60e7d7f59a573a774a904bc2b5c3b4911))

## [1.28.1](https://github.com/stevendejongnl/printer/compare/v1.28.0...v1.28.1) (2026-06-06)

### Bug Fixes

* use constant additional_costs=0.10 matching HA nordpool entity config 3_10_021 ([3db5f71](https://github.com/stevendejongnl/printer/commit/3db5f71da75e693e039f53fd0473f6c820c7079c))

## [1.28.0](https://github.com/stevendejongnl/printer/compare/v1.27.0...v1.28.0) (2026-06-06)

### Features

* Nord Pool NL price backfill + InfluxDB price recorder for historical cost accuracy ([e787bee](https://github.com/stevendejongnl/printer/commit/e787bee23e0a94f2c1f9fed01bcd3c1bd54f0ea0))

## [1.27.0](https://github.com/stevendejongnl/printer/compare/v1.26.0...v1.27.0) (2026-06-06)

### Features

* warn in cost breakdown when electricity data is missing ([5774574](https://github.com/stevendejongnl/printer/commit/577457475de130eabcb284f3416e86758f0dc146))

### Bug Fixes

* switch HA energy statistics to WebSocket — REST endpoint removed in HA 2026 ([fc0c69c](https://github.com/stevendejongnl/printer/commit/fc0c69ce0f4fdc18bfb5b739e3c974aa6742c25e))

## [1.26.0](https://github.com/stevendejongnl/printer/compare/v1.25.4...v1.26.0) (2026-06-06)

### Features

* global search with !h/!s/!p prefix filters — nav icon + / shortcut ([dd5d6d4](https://github.com/stevendejongnl/printer/commit/dd5d6d4fc2ce75769c88347564b9a057bba33d6b))
* Prettier formatting for TypeScript — pre-commit hook + CI check ([226791a](https://github.com/stevendejongnl/printer/commit/226791a0092a56bdbae258107a19bd900b77d294))
* ruff + mypy in CI and pre-commit; fix inline imports; equal card heights per row; outside-click closes hover card ([3ba2ed8](https://github.com/stevendejongnl/printer/commit/3ba2ed8e6ffd12163c08695a8604553c418d94b4))

### Bug Fixes

* load spools in history-page so spool picker dropdown isn't empty ([6977a80](https://github.com/stevendejongnl/printer/commit/6977a80c626c944361de0a610ee4caae46501b8e))
* pre-commit — remove warn_return_any, fix files.py type assert, drop broken type stubs ([f5de6ed](https://github.com/stevendejongnl/printer/commit/f5de6ed58ea583b06796daa5eea61eb8b92bd7c2))
* reconcile also fixes zero-filament-cost prints; spool cost update triggers recalculate ([58590a0](https://github.com/stevendejongnl/printer/commit/58590a0040f21b2cc3818dca24052f20fc4716b7))
* replace type ignores and as-any casts with proper types ([3dce307](https://github.com/stevendejongnl/printer/commit/3dce3077ac3ae04f48cf799e9d598ce5b8870b3f))

## [1.25.4](https://github.com/stevendejongnl/printer/compare/v1.25.3...v1.25.4) (2026-06-06)

### Bug Fixes

* strip HTML tags from enrichment description in hover card ([f4ad996](https://github.com/stevendejongnl/printer/commit/f4ad996878fc50501ec3dce962f56c645383ab0d))

## [1.25.3](https://github.com/stevendejongnl/printer/compare/v1.25.2...v1.25.3) (2026-06-06)

### Bug Fixes

* parse meta JSON string to object when returning project links ([960a5e3](https://github.com/stevendejongnl/printer/commit/960a5e3f5af6d2793cf04f2012a84ac55e9b3497))

## [1.25.2](https://github.com/stevendejongnl/printer/compare/v1.25.1...v1.25.2) (2026-06-06)

### Bug Fixes

* link card via host-level capture click; sort projects by most recent job_id ([8c8ca03](https://github.com/stevendejongnl/printer/commit/8c8ca03f71c0da1697d55dd0f04fae781f3737ac))

## [1.25.1](https://github.com/stevendejongnl/printer/compare/v1.25.0...v1.25.1) (2026-06-06)

### Bug Fixes

* link card mobile/desktop + sort projects by last print time ([a6ed0ea](https://github.com/stevendejongnl/printer/commit/a6ed0eacdd59d8614492115c932d872526866853))

## [1.25.0](https://github.com/stevendejongnl/printer/compare/v1.24.0...v1.25.0) (2026-06-06)

### Features

* link hover card — tap on mobile, always shows open button, fixed position on small screens ([1832299](https://github.com/stevendejongnl/printer/commit/183229944a5da4ac02c34482f966e57d6d5c4aad))

## [1.24.0](https://github.com/stevendejongnl/printer/compare/v1.23.0...v1.24.0) (2026-06-06)

### Features

* hover card on project links — shows cover image, title, description and print settings ([dadbf3c](https://github.com/stevendejongnl/printer/commit/dadbf3c30b67cb3969ac03369f9ad9065e08dc21))

## [1.23.0](https://github.com/stevendejongnl/printer/compare/v1.22.0...v1.23.0) (2026-06-06)

### Features

* support any file type in project uploads (3mf, scad, step, obj, f3d…) ([cc8d38b](https://github.com/stevendejongnl/printer/commit/cc8d38bd7891393f4df192eadcaa3b971b29c3e8))

## [1.22.0](https://github.com/stevendejongnl/printer/compare/v1.21.2...v1.22.0) (2026-06-06)

### Features

* extract print settings from MakerWorld and Printables, display as chips on project links ([5307115](https://github.com/stevendejongnl/printer/commit/53071158223b1ba6abcd25cba839ff49a3c00224))

## [1.21.2](https://github.com/stevendejongnl/printer/compare/v1.21.1...v1.21.2) (2026-06-06)

### Bug Fixes

* readiness probe → /api/version, remove keel annotations (using GitHub Actions) ([244ea57](https://github.com/stevendejongnl/printer/commit/244ea573e050203034be89eb6f306a559b8a771f))

## [1.21.1](https://github.com/stevendejongnl/printer/compare/v1.21.0...v1.21.1) (2026-06-06)

### Bug Fixes

* MakerWorld enrichment via public API (bypasses bot protection) ([4391028](https://github.com/stevendejongnl/printer/commit/4391028b339787182498b32c8b99dd6b556b2d1f))

## [1.21.0](https://github.com/stevendejongnl/printer/compare/v1.20.0...v1.21.0) (2026-06-06)

### Features

* auto-enrich existing project links on startup ([1c7ade1](https://github.com/stevendejongnl/printer/commit/1c7ade1e4e094139f6981e71226339fabceb88db))

## [1.20.0](https://github.com/stevendejongnl/printer/compare/v1.19.2...v1.20.0) (2026-06-06)

### Features

* enrich projects from link OG metadata — cover image, ask on delete ([71c8645](https://github.com/stevendejongnl/printer/commit/71c86453c3dcc1bcdd758b4bc913735753c5d2f6))

## [1.19.2](https://github.com/stevendejongnl/printer/compare/v1.19.1...v1.19.2) (2026-06-06)

### Bug Fixes

* compact idle state row with distinct off/disconnected/idle/complete indicators ([3a57a9e](https://github.com/stevendejongnl/printer/commit/3a57a9eb547eef8bc10fb215f7f26f00e0d7010d))

## [1.19.1](https://github.com/stevendejongnl/printer/compare/v1.19.0...v1.19.1) (2026-06-05)

### Bug Fixes

* poll printer state every 10s — live status always accurate regardless of WS subscription gaps ([0d9bc78](https://github.com/stevendejongnl/printer/commit/0d9bc7855b33d364d1bad6648fbdf0a88a46c10b))

## [1.19.0](https://github.com/stevendejongnl/printer/compare/v1.18.2...v1.19.0) (2026-06-05)

### Features

* auto-refresh project stats + full stat breakdown (avg cost, avg time, longest, avg filament) ([7425428](https://github.com/stevendejongnl/printer/commit/7425428fc5a604ab57457c57f2005941464e6797))

## [1.18.2](https://github.com/stevendejongnl/printer/compare/v1.18.1...v1.18.2) (2026-06-05)

### Bug Fixes

* periodic reconcile every 5min — costs auto-update without manual intervention after missed WS events ([f6b364a](https://github.com/stevendejongnl/printer/commit/f6b364aa31b27de76961f79a8e6323143aa649c1))

## [1.18.1](https://github.com/stevendejongnl/printer/compare/v1.18.0...v1.18.1) (2026-06-05)

### Bug Fixes

* WS watchdog — force reconnect after 90s silence, catches silent subscription loss after Klipper restart ([93dca4f](https://github.com/stevendejongnl/printer/commit/93dca4f2fde7b6f5f2e584735fbcfe5915105699))

## [1.18.0](https://github.com/stevendejongnl/printer/compare/v1.17.0...v1.18.0) (2026-06-04)

### Features

* backfill all prints — energy sensor statistics for accurate historical costs, concurrent reconcile ([e6b388e](https://github.com/stevendejongnl/printer/commit/e6b388e7d5f766045960f9a1a7eda16031cee4e5))

## [1.17.0](https://github.com/stevendejongnl/printer/compare/v1.16.2...v1.17.0) (2026-06-04)

### Features

* page select dropdown in history pagination ([d657c8b](https://github.com/stevendejongnl/printer/commit/d657c8b836523abbc652140671592fa8ccf18d76))

## [1.16.2](https://github.com/stevendejongnl/printer/compare/v1.16.1...v1.16.2) (2026-06-04)

### Bug Fixes

* mobile popup hidden — use :not(.open) so explicit open state isn't overridden ([bf95747](https://github.com/stevendejongnl/printer/commit/bf95747f566d81f4ce5740fd7686fca23098ac44))

## [1.16.1](https://github.com/stevendejongnl/printer/compare/v1.16.0...v1.16.1) (2026-06-04)

### Bug Fixes

* full history — correct total from Moonraker totals endpoint, extend InfluxDB range to 10y ([9480347](https://github.com/stevendejongnl/printer/commit/94803475c3459a9b978d179dd54abc7e70f4d1ef))

## [1.16.0](https://github.com/stevendejongnl/printer/compare/v1.15.2...v1.16.0) (2026-06-04)

### Features

* startup reconciliation — restore costs for prints missed due to pod restarts ([647ad06](https://github.com/stevendejongnl/printer/commit/647ad069fd4e0a0cb02636d771cd8b54fa778650))

## [1.15.2](https://github.com/stevendejongnl/printer/compare/v1.15.1...v1.15.2) (2026-06-04)

### Bug Fixes

* disable hover-open on mobile — prevents double modal on tap ([4c2e5a6](https://github.com/stevendejongnl/printer/commit/4c2e5a6c901f2e8e0378dd6f95a85002e9690ddd))

## [1.15.1](https://github.com/stevendejongnl/printer/compare/v1.15.0...v1.15.1) (2026-06-04)

### Bug Fixes

* project link under filename instead of next to play button, truncated ([6b49bc2](https://github.com/stevendejongnl/printer/commit/6b49bc25e42ff5f29fb594529272d8a2ddbd8579))

## [1.15.0](https://github.com/stevendejongnl/printer/compare/v1.14.5...v1.15.0) (2026-06-04)

### Features

* show project link in history instead of + proj when already linked ([4d0d44d](https://github.com/stevendejongnl/printer/commit/4d0d44d2214bb850d8926647f61cbd8610dcc818))

## [1.14.5](https://github.com/stevendejongnl/printer/compare/v1.14.4...v1.14.5) (2026-06-04)

### Bug Fixes

* disable viewport zoom on input focus on mobile (maximum-scale=1.0) ([78043a0](https://github.com/stevendejongnl/printer/commit/78043a09c700e253f02f2c189f80ef204f8e2d56))

## [1.14.4](https://github.com/stevendejongnl/printer/compare/v1.14.3...v1.14.4) (2026-06-04)

### Bug Fixes

* per-print InfluxDB isolation — timestamp delete, timestamp matching, restore endpoint, job_id tag ([d94a282](https://github.com/stevendejongnl/printer/commit/d94a28288f82f68fde5ba6daeb52c23ec09b316b))

## [1.14.3](https://github.com/stevendejongnl/printer/compare/v1.14.2...v1.14.3) (2026-06-04)

### Bug Fixes

* cost breakdown modal on mobile — bottom sheet with backdrop to close ([28d68ca](https://github.com/stevendejongnl/printer/commit/28d68cae556d6d29315da1effae0dd97a3515c87))

## [1.14.2](https://github.com/stevendejongnl/printer/compare/v1.14.1...v1.14.2) (2026-06-04)

### Bug Fixes

* mobile responsive — nav, projects grid, stats bar, modal widths ([3468c2b](https://github.com/stevendejongnl/printer/commit/3468c2b0f19b72690a5d0dbf7bc9548fab00f70c))

## [1.14.1](https://github.com/stevendejongnl/printer/compare/v1.14.0...v1.14.1) (2026-06-04)

### Bug Fixes

* per-print cost lookup by timestamp — prevents same-file prints sharing one InfluxDB entry ([88b7430](https://github.com/stevendejongnl/printer/commit/88b74306931ed1ee08d108e563b6c64e6b954f7e))

## [1.14.0](https://github.com/stevendejongnl/printer/compare/v1.13.4...v1.14.0) (2026-06-04)

### Features

* assign print to project from history page ([0a8b456](https://github.com/stevendejongnl/printer/commit/0a8b456afeeceb9627f98ace94d57e12c27bddde))
* project detail page — markdown editor, files, links, print picker ([f06d269](https://github.com/stevendejongnl/printer/commit/f06d269f4a8685663514f7cdc38372e899e4a4b4))
* projects API — CRUD, files, links, print association ([8aa2149](https://github.com/stevendejongnl/printer/commit/8aa2149b306e8d665090be25783ab09c6ec67a5a))
* projects grid page, router extension, nav link ([1a60455](https://github.com/stevendejongnl/printer/commit/1a60455d9f16ae59a93657e47933a520efef5d0f))

### Bug Fixes

* markdown prose styles + history button alignment ([ea8d19d](https://github.com/stevendejongnl/printer/commit/ea8d19d2ba6b94d9470b75fd112bc12e35c5a609))

### Documentation

* add projects feature design spec ([d119871](https://github.com/stevendejongnl/printer/commit/d119871b5b0f8aae9099de1ae6a28a7d83345c1a))
* add projects feature implementation plan ([94d4067](https://github.com/stevendejongnl/printer/commit/94d4067389879c5c4be2cb079fa9d01e0746fc3c))

## [1.13.4](https://github.com/stevendejongnl/printer/compare/v1.13.3...v1.13.4) (2026-06-04)

### Bug Fixes

* webcam stream resilience — pause on hidden, 5-error threshold before unavailable ([89a4e0d](https://github.com/stevendejongnl/printer/commit/89a4e0d30b0f90899ae8234a9dbdfec1e7a3a055))

## [1.13.3](https://github.com/stevendejongnl/printer/compare/v1.13.2...v1.13.3) (2026-06-04)

### Bug Fixes

* correct moonraker.get call for disk usage query param ([4532c6b](https://github.com/stevendejongnl/printer/commit/4532c6b82ef6547d7b594005a5e39f1aca426164))

## [1.13.2](https://github.com/stevendejongnl/printer/compare/v1.13.1...v1.13.2) (2026-06-04)

### Bug Fixes

* disk usage from Moonraker files/directory, all-in electricity price sensor ([de36ac5](https://github.com/stevendejongnl/printer/commit/de36ac5f498c64624b7f0fb7581f1fa0a65d6c28))

## [1.13.1](https://github.com/stevendejongnl/printer/compare/v1.13.0...v1.13.1) (2026-06-04)

### Bug Fixes

* use all-in electricity price sensor (spot + energiebelasting + BTW) ([94d7792](https://github.com/stevendejongnl/printer/commit/94d7792b1bd6aadca80bb0d500ad18c41ac2d690))

## [1.13.0](https://github.com/stevendejongnl/printer/compare/v1.12.3...v1.13.0) (2026-06-04)

### Features

* layer from Z+metadata, progress+finish in page title ([2915d85](https://github.com/stevendejongnl/printer/commit/2915d85a5c6eeacbb3bcb13b371087c898d0012a))

## [1.12.3](https://github.com/stevendejongnl/printer/compare/v1.12.2...v1.12.3) (2026-06-04)

### Bug Fixes

* proxy webcam URLs + suppress standby idle flash + fix 0s elapsed display ([59e044b](https://github.com/stevendejongnl/printer/commit/59e044bc66019fa2611faf5a7a6cb2b8d6cf3500))

## [1.12.2](https://github.com/stevendejongnl/printer/compare/v1.12.1...v1.12.2) (2026-06-04)

### Bug Fixes

* print-ready modal — correct flow when Pi stays on, plug toggle → firmware step → klippy wait ([a185316](https://github.com/stevendejongnl/printer/commit/a18531627408d452818f86751bf952eb7cda57b9))

## [1.12.1](https://github.com/stevendejongnl/printer/compare/v1.12.0...v1.12.1) (2026-06-04)

### Bug Fixes

* power-on modal retries print every 5s, handle klippy_ready event, no more infinite spinner ([4098abd](https://github.com/stevendejongnl/printer/commit/4098abda67924fe7380075e8fb9e9d982561359d))

### Code Refactoring

* move all inline imports to module top level ([b90236e](https://github.com/stevendejongnl/printer/commit/b90236e556cb2ec738750f4779bc6cd1e5ba6f07))

## [1.12.0](https://github.com/stevendejongnl/printer/compare/v1.11.2...v1.12.0) (2026-06-04)

### Features

* STL upload button on history rows + fix always-inject (drop already_has_thumbnails guard) ([3f7a201](https://github.com/stevendejongnl/printer/commit/3f7a201471ba9a81ebb8b5d27fef510acf104bee))

## [1.11.2](https://github.com/stevendejongnl/printer/compare/v1.11.1...v1.11.2) (2026-06-04)

### Bug Fixes

* remove loading=lazy from file browser thumbnails so [@error](https://github.com/error) fires and ⊕ button shows ([7a7c590](https://github.com/stevendejongnl/printer/commit/7a7c5907f60b55a876c5bdcdaa6a66c48c8678cc))

## [1.11.1](https://github.com/stevendejongnl/printer/compare/v1.11.0...v1.11.1) (2026-06-04)

### Reverts

* remove toolpath fallback — show nothing if no thumbnail, use STL upload instead ([9702104](https://github.com/stevendejongnl/printer/commit/9702104220df4e86e0c4380f993d16369737cffd))

## [1.11.0](https://github.com/stevendejongnl/printer/compare/v1.10.0...v1.11.0) (2026-06-04)

### Features

* add DELETE /api/files/thumbnail/cache endpoint for cache invalidation ([3942fe9](https://github.com/stevendejongnl/printer/commit/3942fe9a3fced257ef9d681269232cbc5603364c))

## [1.10.0](https://github.com/stevendejongnl/printer/compare/v1.9.0...v1.10.0) (2026-06-04)

### Features

* isometric 3D toolpath preview with height-based colour gradient ([f0e3b1b](https://github.com/stevendejongnl/printer/commit/f0e3b1b790c57119e5f68985536511e24601dcb9))

## [1.9.0](https://github.com/stevendejongnl/printer/compare/v1.8.3...v1.9.0) (2026-06-04)

### Features

* print-ready modal — power on + firmware restart flow before starting a print ([d7077dd](https://github.com/stevendejongnl/printer/commit/d7077dd67fe6fb50d163efbe552956ec0eced1fb))

## [1.8.3](https://github.com/stevendejongnl/printer/compare/v1.8.2...v1.8.3) (2026-06-04)

### Bug Fixes

* use Moonraker .thumbs/ (3D preview) as primary thumbnail source, fall back to embedded then toolpath ([309dfbb](https://github.com/stevendejongnl/printer/commit/309dfbbe4f98adf188e2e58727fe84852db98319))

## [1.8.2](https://github.com/stevendejongnl/printer/compare/v1.8.1...v1.8.2) (2026-06-04)

### Bug Fixes

* catch httpx.HTTPStatusError directly to properly convert Moonraker 404 to HTTP 404 ([89597e5](https://github.com/stevendejongnl/printer/commit/89597e50115fe296994b33d72869189b22110e7f))

## [1.8.1](https://github.com/stevendejongnl/printer/compare/v1.8.0...v1.8.1) (2026-06-04)

### Bug Fixes

* return 404 (not 502) when gcode file not found on printer, use 128KB read ([96a0ca8](https://github.com/stevendejongnl/printer/commit/96a0ca87c4e47835624bec368af10e4454f9a42f))

## [1.8.0](https://github.com/stevendejongnl/printer/compare/v1.7.4...v1.8.0) (2026-06-04)

### Features

* render gcode toolpath as thumbnail fallback when no embedded thumbnail exists ([a990b0c](https://github.com/stevendejongnl/printer/commit/a990b0c614f69af06d77db418f16a89f5668695e))

## [1.7.4](https://github.com/stevendejongnl/printer/compare/v1.7.3...v1.7.4) (2026-06-04)

### Bug Fixes

* handle CRLF line endings and thumbnail_JPG format (OrcaSlicer/BambuStudio) ([f4aa88c](https://github.com/stevendejongnl/printer/commit/f4aa88c6d96d409080e9891a352e6a8274bfda67))

## [1.7.3](https://github.com/stevendejongnl/printer/compare/v1.7.2...v1.7.3) (2026-06-04)

### Bug Fixes

* increase partial gcode read to 128KB for large Cura thumbnails ([a6d0af2](https://github.com/stevendejongnl/printer/commit/a6d0af28aea4c386d6ab54c454a09f883b27795c))

## [1.7.2](https://github.com/stevendejongnl/printer/compare/v1.7.1...v1.7.2) (2026-06-04)

### Bug Fixes

* don't render file list when modal closed — prevents 180 thumbnail requests on page load ([8d77e14](https://github.com/stevendejongnl/printer/commit/8d77e14a8390dc77c0ff4c7f4ae9bb3f07b8268f))

## [1.7.1](https://github.com/stevendejongnl/printer/compare/v1.7.0...v1.7.1) (2026-06-04)

### Performance Improvements

* lazy-load thumbnails to avoid flooding server with 180 simultaneous requests ([b859f35](https://github.com/stevendejongnl/printer/commit/b859f35b3d124568bf0a91dcb4566038cf74d49f))

## [1.7.0](https://github.com/stevendejongnl/printer/compare/v1.6.1...v1.7.0) (2026-06-04)

### Features

* thumbnails in history/recent-prints, partial gcode fetch, in-memory cache ([92e2506](https://github.com/stevendejongnl/printer/commit/92e2506e658bccf40282b22aede7b2072973d936))

## [1.6.1](https://github.com/stevendejongnl/printer/compare/v1.6.0...v1.6.1) (2026-06-04)

### Bug Fixes

* **thumbnails:** extract directly from embedded gcode comments, bypass Moonraker extraction ([0a299eb](https://github.com/stevendejongnl/printer/commit/0a299eb43a2b8096f7b2e4827548be257dd80c94))

## [1.6.0](https://github.com/stevendejongnl/printer/compare/v1.5.4...v1.6.0) (2026-06-04)

### Features

* version badge in topbar, fix thumbnail 404 (inline base64 + dual URL fallback) ([3dc0ed9](https://github.com/stevendejongnl/printer/commit/3dc0ed9abf1d840cdffa3f9fe8a67288aa292004))

## [1.5.4](https://github.com/stevendejongnl/printer/compare/v1.5.3...v1.5.4) (2026-06-03)

### Bug Fixes

* **webcam:** iOS snapshot polling fallback — MJPEG not supported in iOS Safari ([4440adb](https://github.com/stevendejongnl/printer/commit/4440adbb0a692d72851541429492a86174e704ad))

## [1.5.3](https://github.com/stevendejongnl/printer/compare/v1.5.2...v1.5.3) (2026-06-03)

### Bug Fixes

* recalculate cost button, HA fallback in recorder, history dynamic refresh ([bbbe357](https://github.com/stevendejongnl/printer/commit/bbbe35722588e45a2babff8a500cac13c5c1832f))

## [1.5.2](https://github.com/stevendejongnl/printer/compare/v1.5.1...v1.5.2) (2026-06-03)

### Bug Fixes

* 30s HA settle delay, broadcast history_updated SSE, auto-refresh history on print complete ([4993e9c](https://github.com/stevendejongnl/printer/commit/4993e9c6a706ba784ad8159805b565d34a1a5d27))

## [1.5.1](https://github.com/stevendejongnl/printer/compare/v1.5.0...v1.5.1) (2026-06-03)

### Bug Fixes

* **printer:** seed full state via REST after WS connect to always populate layer info ([d784f4c](https://github.com/stevendejongnl/printer/commit/d784f4cf99f66bff44efc286b4e202d7dfb64f7f))

## [1.5.0](https://github.com/stevendejongnl/printer/compare/v1.4.0...v1.5.0) (2026-06-03)

### Features

* **ui:** Fluidd-style live status — speed, filament, layers, finish time, progress ring ([a027a25](https://github.com/stevendejongnl/printer/commit/a027a25c393781968d07c80a3f4c8e3d7f9e6c09))

## [1.4.0](https://github.com/stevendejongnl/printer/compare/v1.3.2...v1.4.0) (2026-06-03)

### Features

* **ci:** add self-hosted k8s deploy job after docker push ([22eb3eb](https://github.com/stevendejongnl/printer/commit/22eb3eb1745ec30ab0b426bedd7414c078e158b2))

## [1.3.2](https://github.com/stevendejongnl/printer/compare/v1.3.1...v1.3.2) (2026-06-03)

### Bug Fixes

* subscribe to display_status for progress, merge partial updates for layer/state ([f0a426a](https://github.com/stevendejongnl/printer/commit/f0a426a068dce560b9daafb039ffaf6f1911b4ec))

## [1.3.1](https://github.com/stevendejongnl/printer/compare/v1.3.0...v1.3.1) (2026-06-03)

### Bug Fixes

* merge partial Moonraker status updates to prevent temp/state flipping to zero ([f7d6adb](https://github.com/stevendejongnl/printer/commit/f7d6adbe45368d8e56ddb5192a34937e6a9a1c02))
* read initial printer state from WS subscription result ([afcf431](https://github.com/stevendejongnl/printer/commit/afcf43196e70d0e195feff35e9e033855ac8fca2))

## [1.3.0](https://github.com/stevendejongnl/printer/compare/v1.2.0...v1.3.0) (2026-06-03)

### Features

* **files:** generate STL thumbnail and embed into gcode on-demand ([0309357](https://github.com/stevendejongnl/printer/commit/0309357b8c14831f87b44d163d8db536a88a777f))

## [1.2.0](https://github.com/stevendejongnl/printer/compare/v1.1.4...v1.2.0) (2026-06-03)

### Features

* **files:** thumbnail preview in file browser for Cura gcode files ([f2b04f0](https://github.com/stevendejongnl/printer/commit/f2b04f017b6862b6bef2437bf8bd82815f9aa158))

## [1.1.4](https://github.com/stevendejongnl/printer/compare/v1.1.3...v1.1.4) (2026-06-02)

### Bug Fixes

* full mobile responsive pass — history cards, spools grid, touch popup ([afaacdd](https://github.com/stevendejongnl/printer/commit/afaacddcbf75257d7de006bf4e582bacf4862544))

## [1.1.3](https://github.com/stevendejongnl/printer/compare/v1.1.2...v1.1.3) (2026-06-02)

### Bug Fixes

* read Cura filament_total mm not filament_weight_total ([d5d447b](https://github.com/stevendejongnl/printer/commit/d5d447b040330fdeff5c22f4ac22620ad6226fff))

## [1.1.2](https://github.com/stevendejongnl/printer/compare/v1.1.1...v1.1.2) (2026-06-02)

### Bug Fixes

* **security:** cap chunk count/size, stream assembly to tempfile ([c16164b](https://github.com/stevendejongnl/printer/commit/c16164b7e59a1bfcead04b1b8fde6cb50fcc4dec))

## [1.1.1](https://github.com/stevendejongnl/printer/compare/v1.1.0...v1.1.1) (2026-06-02)

### Bug Fixes

* **security:** prevent path traversal in chunked upload endpoint ([7a35da8](https://github.com/stevendejongnl/printer/commit/7a35da8c2e2b484ff862243b10e582ceec28d4e3))

## [1.1.0](https://github.com/stevendejongnl/printer/compare/v1.0.11...v1.1.0) (2026-06-02)

### Features

* chunked upload bypasses Cloudflare 100MB limit ([6e1447f](https://github.com/stevendejongnl/printer/commit/6e1447f52e13918d648898c6616a10f4dbd371de))

## [1.0.11](https://github.com/stevendejongnl/printer/compare/v1.0.10...v1.0.11) (2026-06-02)

### Bug Fixes

* enforce 100MB Cloudflare free plan upload limit ([46dc191](https://github.com/stevendejongnl/printer/commit/46dc191b83435b4b75bc12146d61e6b198ce3d83))

## [1.0.10](https://github.com/stevendejongnl/printer/compare/v1.0.9...v1.0.10) (2026-06-02)

### Bug Fixes

* nginx 256m body-size limit and 300s upload timeout ([fe2d125](https://github.com/stevendejongnl/printer/commit/fe2d12553d6f79713823f1c32dca16c512c081a6))

## [1.0.9](https://github.com/stevendejongnl/printer/compare/v1.0.8...v1.0.9) (2026-06-02)

### Bug Fixes

* prevent parent re-render from overwriting uploaded filename ([f36d113](https://github.com/stevendejongnl/printer/commit/f36d113a97c582359b326382de4645ff33bcd92d))

## [1.0.8](https://github.com/stevendejongnl/printer/compare/v1.0.7...v1.0.8) (2026-06-02)

### Bug Fixes

* add 60s timeout to file upload, improve error messages ([2faba58](https://github.com/stevendejongnl/printer/commit/2faba58b5dc12d35d994cc7986e17b1cd89bc9e7))

## [1.0.7](https://github.com/stevendejongnl/printer/compare/v1.0.6...v1.0.7) (2026-06-02)

### Bug Fixes

* add drag-and-drop support to gcode upload zone ([6d6ed23](https://github.com/stevendejongnl/printer/commit/6d6ed236f17e8dba97a0476c8778878c0ca02a55))

## [1.0.6](https://github.com/stevendejongnl/printer/compare/v1.0.5...v1.0.6) (2026-06-02)

### Bug Fixes

* actually upload file to Moonraker instead of dispatching unhandled event ([9ed1cc0](https://github.com/stevendejongnl/printer/commit/9ed1cc0147261bf619425f3632c7363a3ef77d9d))

## [1.0.5](https://github.com/stevendejongnl/printer/compare/v1.0.4...v1.0.5) (2026-06-02)

### Bug Fixes

* file input display:none blocks programmatic click ([5ae79b6](https://github.com/stevendejongnl/printer/commit/5ae79b6d35497306e84775eb3bef4add0b767f8b))

## [1.0.4](https://github.com/stevendejongnl/printer/compare/v1.0.3...v1.0.4) (2026-06-02)

### Bug Fixes

* file upload click not working in cost predictor ([13d8a70](https://github.com/stevendejongnl/printer/commit/13d8a70871c3b265d3cb0234fbdb5a6887f3fc19))

## [1.0.3](https://github.com/stevendejongnl/printer/compare/v1.0.2...v1.0.3) (2026-06-02)

### Bug Fixes

* **ci:** use gh api to get release SHA instead of git fetch ([49b8cc4](https://github.com/stevendejongnl/printer/commit/49b8cc426d05093809d27f33bcddfdca75ebe829))

## [1.0.2](https://github.com/stevendejongnl/printer/compare/v1.0.1...v1.0.2) (2026-06-02)

### Bug Fixes

* **ci:** use GITHUB_TOKEN instead of expired PAT for semantic-release ([e7597db](https://github.com/stevendejongnl/printer/commit/e7597db60eb824d465f52f11a3f40502fe3e278a))

## [1.0.1](https://github.com/stevendejongnl/printer/compare/v1.0.0...v1.0.1) (2026-06-02)


### Bug Fixes

* restore git credentials for semantic-release changelog push ([2be4a2e](https://github.com/stevendejongnl/printer/commit/2be4a2edc0112eae7ca7b9e4510137f4acb7c2d2))

# 1.0.0 (2026-06-02)


### Bug Fixes

* k8s PV, imagePullSecret, storage class, SSE ingress annotations ([833bcac](https://github.com/stevendejongnl/printer/commit/833bcac63b44e9130555a1fcd8a8fcef3f6d7b94))
* mobile responsive layout across all components ([b3afa77](https://github.com/stevendejongnl/printer/commit/b3afa775c72c2748f090c9a030168103683c5838))


### Features

* add print buttons to history, history-page, and cost predictor ([fb06c05](https://github.com/stevendejongnl/printer/commit/fb06c0520e1cdb5a37eecca10cffef8a35055080))
* controls, webcam, history, spools, k8s deployment ([72f5f85](https://github.com/stevendejongnl/printer/commit/72f5f85d381cb8aa13095196304ce349928bd392))
* implement printer dashboard — FastAPI + Lit + SSE ([2ac854b](https://github.com/stevendejongnl/printer/commit/2ac854b012ca5463bf529c5073565bf2ff0aef52))
* semantic versioning + Keel auto-deploy ([837a515](https://github.com/stevendejongnl/printer/commit/837a5153f722b7acf0faf847e824abef8a052d51))
