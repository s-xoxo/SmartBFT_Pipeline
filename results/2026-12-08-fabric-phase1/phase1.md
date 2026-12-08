
### 4 orderers, depth 1 (2/2 repeats)

| |p1base|p1all|
|---|---:|---:|
|TPS (Caliper)|113.5 (112.8–114.2)|107.1 (100.9–113.3) -5.6%|
|blocks/s (whole load)|11.735 (11.73–11.74)|11.405 (11.04–11.77) -2.8%|
|blocks/s (steady part)|11.73 (11.73–11.73)|11.4 (11.04–11.76) -2.8%|
|CPU ms per block, all orderers|61.005 (60.97–61.04)|71.82 (60.03–83.61) +17.7%|
|CPU cores, all orderers|0.577 (0.571–0.583)|0.637 (0.569–0.705) +10.4%|
|commit signatures verified per sequence per node|2.575 (2.55–2.6)|2 (2–2) -22.3% **clear**|
|wire encodings per sequence (cluster)|28.85 (28.73–28.97)|10.945 (10.83–11.06) -62.1% **clear**|
|wire encodings per message sent|1 (1–1)|0.3771 (0.3746–0.3797) -62.3% **clear**|
|allocated kB per block, all orderers|17303.6 (17292.9–17314.3)|17062.3 (16912–17212.6) -1.4% **clear**|
|allocated objects per block|37557.5 (37525–37590)|35884 (35313–36455) -4.5% **clear**|
|GC CPU ms per block|6.845 (6.771–6.919)|9.3385 (6.65–12.027) +36.4%|
|goroutines per orderer (median)|92.5 (90–95)|93 (92–94) +0.5%|
|runnable goroutine wait p50 (us)|0.6 (0.6–0.6)|1.1 (0.9–1.3) +83.3% **clear**|
|runnable goroutine wait p99 (us)|655.4 (655.4–655.4)|655.35 (524.3–786.4) -0.0%|
|times a goroutine became runnable, per block|190.5 (190–191)|171 (165–177) -10.2% **clear**|
|leader: propose to delivered p50 (ms)|85.152 (85.096–85.208)|85.0495 (84.383–85.716) -0.1%|
|leader: propose to delivered p95 (ms)|89.169 (88.927–89.411)|96.7745 (91.229–102.32) +8.5% **clear**|
|follower: pre-prepare to delivered p50 (ms)|55.913 (55.833–55.993)|55.813 (55.361–56.265) -0.2%|
|leader: prepare quorum arrived to counted p50 (ms)|0.009 (0.009–0.009)|0.006 (0.006–0.006) -33.3% **clear**|
|leader: commit quorum arrived to verified and counted p50 (ms)|0.2395 (0.232–0.247)|0.227 (0.215–0.239) -5.2%|
|follower: prepare quorum arrived to counted p50 (ms)|0.01 (0.01–0.01)|0.008 (0.007–0.009) -20.0% **clear**|
|follower: commit quorum arrived to verified and counted p50 (ms)|0.241 (0.237–0.245)|0.229 (0.217–0.241) -5.0%|
|client latency p50 (s)|2.3405 (2.335–2.346)|2.491 (2.367–2.615) +6.4% **clear**|
|view changes (most on one orderer)|0 (0–0)|0 (0–0)|

### 4 orderers, depth 4 (2/2 repeats)

| |p1base|p1all|
|---|---:|---:|
|TPS (Caliper)|396.85 (353–440.7)|420.2 (419.3–421.1) +5.9%|
|blocks/s (whole load)|41.305 (37.09–45.52)|43.555 (43.32–43.79) +5.4%|
|blocks/s (steady part)|40.935 (36.39–45.48)|43.705 (43.3–44.11) +6.8%|
|CPU ms per block, all orderers|46.635 (37.06–56.21)|40.07 (37.91–42.23) -14.1%|
|CPU cores, all orderers|1.498 (1.353–1.643)|1.39 (1.317–1.463) -7.2%|
|commit signatures verified per sequence per node|2.495 (2.49–2.5)|2 (2–2) -19.8% **clear**|
|wire encodings per sequence (cluster)|29.45 (29.43–29.47)|11.185 (11.18–11.19) -62.0% **clear**|
|wire encodings per message sent|1 (1–1)|0.3799 (0.3797–0.3801) -62.0% **clear**|
|allocated kB per block, all orderers|17681.5 (17575.1–17787.9)|17339.3 (17242.3–17436.3) -1.9% **clear**|
|allocated objects per block|33120.5 (32621–33620)|31595 (30550–32640) -4.6%|
|GC CPU ms per block|7.7365 (4.069–11.404)|5.1405 (4.787–5.494) -33.6%|
|goroutines per orderer (median)|89 (89–89)|89 (89–89) +0.0%|
|runnable goroutine wait p50 (us)|0.7 (0.6–0.8)|0.95 (0.9–1) +35.7% **clear**|
|runnable goroutine wait p99 (us)|1245.2 (655.4–1835)|917.5 (786.4–1048.6) -26.3%|
|times a goroutine became runnable, per block|133 (129–137)|118.5 (118–119) -10.9% **clear**|
|leader: propose to delivered p50 (ms)|89.159 (86.286–92.032)|86.647 (85.934–87.36) -2.8%|
|leader: propose to delivered p95 (ms)|149.54 (100.585–198.495)|114.121 (108.647–119.594) -23.7%|
|follower: pre-prepare to delivered p50 (ms)|58.369 (56.84–59.898)|56.8875 (56.453–57.322) -2.5%|
|leader: prepare quorum arrived to counted p50 (ms)|0.01 (0.008–0.012)|0.0065 (0.006–0.007) -35.0% **clear**|
|leader: commit quorum arrived to verified and counted p50 (ms)|0.2575 (0.204–0.311)|0.206 (0.201–0.211) -20.0%|
|follower: prepare quorum arrived to counted p50 (ms)|0.0115 (0.009–0.014)|0.0075 (0.007–0.008) -34.8% **clear**|
|follower: commit quorum arrived to verified and counted p50 (ms)|0.2755 (0.212–0.339)|0.211 (0.196–0.226) -23.4%|
|client latency p50 (s)|0.5975 (0.57–0.625)|0.5995 (0.577–0.622) +0.3%|
|view changes (most on one orderer)|0 (0–0)|0 (0–0)|

### 8 orderers, depth 1 (2/2 repeats)

| |p1base|p1all|
|---|---:|---:|
|TPS (Caliper)|107.35 (106.9–107.8)|107.3 (107.1–107.5) -0.0%|
|blocks/s (whole load)|11.04 (10.96–11.12)|11.02 (10.95–11.09) -0.2%|
|blocks/s (steady part)|11.065 (11.01–11.12)|11 (10.95–11.05) -0.6%|
|CPU ms per block, all orderers|132.925 (132.29–133.56)|127.325 (126.05–128.6) -4.2% **clear**|
|CPU cores, all orderers|1.191 (1.191–1.191)|1.1385 (1.125–1.152) -4.4% **clear**|
|commit signatures verified per sequence per node|6.035 (6.03–6.04)|5 (5–5) -17.1% **clear**|
|wire encodings per sequence (cluster)|126.815 (126.71–126.92)|23.435 (23.38–23.49) -81.5% **clear**|
|wire encodings per message sent|1 (1–1)|0.1861 (0.1858–0.1865) -81.4% **clear**|
|allocated kB per block, all orderers|38288.1 (38241.7–38334.4)|36881.4 (36784.9–36977.9) -3.7% **clear**|
|allocated objects per block|94664.5 (94521–94808)|83288 (82717–83859) -12.0% **clear**|
|GC CPU ms per block|21.688 (20.39–22.986)|22.065 (20.422–23.708) +1.7%|
|goroutines per orderer (median)|138 (138–138)|139 (138–140) +0.7%|
|runnable goroutine wait p50 (us)|0.9 (0.9–0.9)|1.5 (1.5–1.5) +66.7% **clear**|
|runnable goroutine wait p99 (us)|1179.65 (1048.6–1310.7)|1310.7 (1310.7–1310.7) +11.1%|
|times a goroutine became runnable, per block|473 (469–477)|403 (394–412) -14.8% **clear**|
|leader: propose to delivered p50 (ms)|88.793 (88.775–88.811)|88.5285 (88.343–88.714) -0.3% **clear**|
|leader: propose to delivered p95 (ms)|102.944 (100.356–105.531)|105.001 (103.961–106.04) +2.0%|
|follower: pre-prepare to delivered p50 (ms)|58.7195 (58.676–58.763)|58.6845 (58.639–58.73) -0.1%|
|leader: prepare quorum arrived to counted p50 (ms)|0.006 (0.006–0.006)|0.005 (0.005–0.005) -16.7% **clear**|
|leader: commit quorum arrived to verified and counted p50 (ms)|0.316 (0.312–0.32)|0.294 (0.277–0.311) -7.0% **clear**|
|follower: prepare quorum arrived to counted p50 (ms)|0.006 (0.006–0.006)|0.005 (0.005–0.005) -16.7% **clear**|
|follower: commit quorum arrived to verified and counted p50 (ms)|0.3115 (0.306–0.317)|0.3125 (0.31–0.315) +0.3%|
|client latency p50 (s)|2.547 (2.515–2.579)|2.5895 (2.561–2.618) +1.7%|
|view changes (most on one orderer)|0 (0–0)|0 (0–0)|

### 8 orderers, depth 4 (2/2 repeats)

| |p1base|p1all|
|---|---:|---:|
|TPS (Caliper)|333.1 (308.1–358.1)|322.55 (313.5–331.6) -3.2%|
|blocks/s (whole load)|34.56 (31.76–37.36)|33.965 (33.62–34.31) -1.7%|
|blocks/s (steady part)|34.45 (31.92–36.98)|33.46 (32.72–34.2) -2.9%|
|CPU ms per block, all orderers|103.585 (96.16–111.01)|103.745 (101.55–105.94) +0.2%|
|CPU cores, all orderers|2.8355 (2.825–2.846)|2.772 (2.751–2.793) -2.2% **clear**|
|commit signatures verified per sequence per node|6.015 (6–6.03)|5 (5–5) -16.9% **clear**|
|wire encodings per sequence (cluster)|128 (127.83–128.17)|24.645 (24.6–24.69) -80.7% **clear**|
|wire encodings per message sent|1 (1–1)|0.193 (0.1928–0.1933) -80.7% **clear**|
|allocated kB per block, all orderers|38220.9 (38196.5–38245.4)|37055.3 (36784.6–37326.1) -3.0% **clear**|
|allocated objects per block|82330.5 (82312–82349)|74244 (74147–74341) -9.8% **clear**|
|GC CPU ms per block|29.2705 (20.767–37.774)|29.6925 (28.799–30.586) +1.4%|
|goroutines per orderer (median)|137 (137–137)|137 (137–137) +0.0%|
|runnable goroutine wait p50 (us)|1.3 (1.3–1.3)|1.9 (1.8–2) +46.2% **clear**|
|runnable goroutine wait p99 (us)|4194.35 (2097.2–6291.5)|4718.6 (4194.3–5242.9) +12.5%|
|times a goroutine became runnable, per block|356 (342–370)|299 (288–310) -16.0% **clear**|
|leader: propose to delivered p50 (ms)|99.6215 (99.381–99.862)|100.425 (99.383–101.467) +0.8%|
|leader: propose to delivered p95 (ms)|201.115 (157.608–244.623)|211.392 (197.428–225.355) +5.1%|
|follower: pre-prepare to delivered p50 (ms)|65.452 (65.345–65.559)|66.167 (65.667–66.667) +1.1% **clear**|
|leader: prepare quorum arrived to counted p50 (ms)|0.009 (0.008–0.01)|0.0065 (0.006–0.007) -27.8% **clear**|
|leader: commit quorum arrived to verified and counted p50 (ms)|0.6865 (0.675–0.698)|0.616 (0.599–0.633) -10.3% **clear**|
|follower: prepare quorum arrived to counted p50 (ms)|0.0095 (0.008–0.011)|0.007 (0.007–0.007) -26.3% **clear**|
|follower: commit quorum arrived to verified and counted p50 (ms)|0.6865 (0.58–0.793)|0.794 (0.769–0.819) +15.7%|
|client latency p50 (s)|0.742 (0.711–0.773)|0.7245 (0.709–0.74) -2.4%|
|view changes (most on one orderer)|0 (0–0)|0 (0–0)|

### 16 orderers, depth 1 (2/2 repeats)

| |p1base|p1all|
|---|---:|---:|
|TPS (Caliper)|89.25 (87.1–91.4)|85.6 (77.9–93.3) -4.1%|
|blocks/s (whole load)|9.195 (8.98–9.41)|9.02 (8.33–9.71) -1.9%|
|blocks/s (steady part)|9.195 (9–9.39)|9.015 (8.35–9.68) -2.0%|
|CPU ms per block, all orderers|328.65 (305.22–352.08)|339.6 (289.47–389.73) +3.3%|
|CPU cores, all orderers|2.4535 (2.339–2.568)|2.401 (2.251–2.551) -2.1%|
|commit signatures verified per sequence per node|12.32 (12.3–12.34)|10 (10–10) -18.8% **clear**|
|wire encodings per sequence (cluster)|538.405 (537.73–539.08)|58.24 (56.09–60.39) -89.2% **clear**|
|wire encodings per message sent|1 (1–1)|0.1119 (0.1081–0.1157) -88.8% **clear**|
|allocated kB per block, all orderers|87667.1 (87190.4–88143.9)|80131.1 (79910.2–80352) -8.6% **clear**|
|allocated objects per block|240155 (234722–245588)|188724 (186380–191069) -21.4% **clear**|
|GC CPU ms per block|127.129 (112.692–141.567)|137.618 (90.236–184.999) +8.2%|
|goroutines per orderer (median)|234.5 (234–235)|235 (234–236) +0.2%|
|runnable goroutine wait p50 (us)|1.3 (1.3–1.3)|2.2 (1.8–2.6) +69.2% **clear**|
|runnable goroutine wait p99 (us)|2359.3 (2097.2–2621.4)|2621.45 (2097.2–3145.7) +11.1%|
|times a goroutine became runnable, per block|1509.5 (1459–1560)|1187.5 (1143–1232) -21.3% **clear**|
|leader: propose to delivered p50 (ms)|100.144 (99.096–101.192)|101.525 (97.324–105.726) +1.4%|
|leader: propose to delivered p95 (ms)|162.351 (149.205–175.497)|162.964 (132.552–193.376) +0.4%|
|follower: pre-prepare to delivered p50 (ms)|66.318 (65.825–66.811)|67.163 (64.884–69.442) +1.3%|
|leader: prepare quorum arrived to counted p50 (ms)|0.0065 (0.006–0.007)|0.005 (0.005–0.005) -23.1% **clear**|
|leader: commit quorum arrived to verified and counted p50 (ms)|0.6995 (0.556–0.843)|1.1325 (0.998–1.267) +61.9% **clear**|
|follower: prepare quorum arrived to counted p50 (ms)|0.0065 (0.006–0.007)|0.005 (0.005–0.005) -23.1% **clear**|
|follower: commit quorum arrived to verified and counted p50 (ms)|0.7525 (0.743–0.762)|1.028 (0.953–1.103) +36.6% **clear**|
|client latency p50 (s)|3.0895 (2.954–3.225)|3.09 (2.755–3.425) +0.0%|
|view changes (most on one orderer)|0 (0–0)|0 (0–0)|

### 16 orderers, depth 4 (2/2/2/2/2/2 repeats)

| |p1base|p1a1|p1a2|p1a3|p1a4|p1all|
|---|---:|---:|---:|---:|---:|---:|
|TPS (Caliper)|123.85 (106.7–141)|109.9 (82.4–137.4) -11.3%|123.1 (96.6–149.6) -0.6%|140.65 (133.8–147.5) +13.6%|147.45 (137.5–157.4) +19.1%|121.45 (94.1–148.8) -1.9%|
|blocks/s (whole load)|13.815 (12.31–15.32)|12.685 (9.65–15.72) -8.2%|13.635 (11.08–16.19) -1.3%|15.42 (14.69–16.15) +11.6%|15.745 (14.41–17.08) +14.0%|12.75 (9.63–15.87) -7.7%|
|blocks/s (steady part)|13.75 (12.28–15.22)|12.61 (9.12–16.1) -8.3%|13.33 (11.08–15.58) -3.1%|15.3 (14.99–15.61) +11.3%|15.595 (14.55–16.64) +13.4%|12.77 (9.63–15.91) -7.1%|
|CPU ms per block, all orderers|352.705 (302.95–402.46)|408.29 (310.76–505.82) +15.8%|359.935 (294–425.87) +2.0%|309.125 (304.07–314.18) -12.4%|299.84 (290.32–309.36) -15.0%|382.705 (286.01–479.4) +8.5%|
|CPU cores, all orderers|3.7275 (3.701–3.754)|3.794 (3.767–3.821) +1.8% **clear**|3.7745 (3.734–3.815) +1.3%|3.781 (3.677–3.885) +1.4%|3.8415 (3.739–3.944) +3.1%|3.831 (3.697–3.965) +2.8%|
|commit signatures verified per sequence per node|12.41 (12.37–12.45)|12.285 (12.18–12.39) -1.0%|10 (10–10) -19.4% **clear**|12.39 (12.36–12.42) -0.2%|12.47 (12.45–12.49) +0.5%|10 (10–10) -19.4% **clear**|
|wire encodings per sequence (cluster)|549.05 (548.35–549.75)|551.295 (541.59–561) +0.4%|548.05 (541.82–554.28) -0.2%|77.04 (76.33–77.75) -86.0% **clear**|546.125 (543.48–548.77) -0.5%|74.685 (72.24–77.13) -86.4% **clear**|
|wire encodings per message sent|1 (1–1)|1 (1–1) +0.0%|1 (1–1) +0.0%|0.1409 (0.1399–0.1418) -85.9% **clear**|1 (1–1) +0.0%|0.1366 (0.133–0.1403) -86.3% **clear**|
|allocated kB per block, all orderers|86002.9 (85316–86689.8)|84297.6 (84186.8–84408.4) -2.0% **clear**|82887.2 (82471.6–83302.9) -3.6% **clear**|85896.6 (85860.1–85933.2) -0.1%|85242.6 (84464.7–86020.4) -0.9%|79019.4 (78577–79461.7) -8.1% **clear**|
|allocated objects per block|211965 (210387–213543)|195200 (193475–196926) -7.9% **clear**|206248 (204317–208180) -2.7% **clear**|214200 (213531–214869) +1.1%|208111 (206991–209231) -1.8% **clear**|173226 (171368–175083) -18.3% **clear**|
|GC CPU ms per block|305.42 (243.743–367.096)|480.609 (232.879–728.339) +57.4%|330.841 (222.125–439.558) +8.3%|259.899 (258.899–260.899) -14.9%|243.665 (230.779–256.551) -20.2%|443.324 (236.305–650.342) +45.2%|
|goroutines per orderer (median)|235 (234–236)|240.5 (238–243) +2.3% **clear**|235.5 (233–238) +0.2%|235.5 (235–236) +0.2%|234 (233–235) -0.4%|234.5 (233–236) -0.2%|
|runnable goroutine wait p50 (us)|1.4 (1.3–1.5)|1.4 (1.3–1.5) +0.0%|1.65 (1.5–1.8) +17.9%|1.3 (1.3–1.3) -7.1%|3.1 (3.1–3.1) +121.4% **clear**|3.1 (2.6–3.6) +121.4% **clear**|
|runnable goroutine wait p99 (us)|8912.9 (7340–10485.8)|9961.45 (7340–12582.9) +11.8%|8388.65 (6291.5–10485.8) -5.9%|7340 (7340–7340) -17.6%|7864.3 (7340–8388.6) -11.8%|11010 (7340–14680.1) +23.5%|
|times a goroutine became runnable, per block|1512.5 (1404–1621)|1685 (1474–1896) +11.4%|1511 (1394–1628) -0.1%|1522.5 (1519–1526) +0.7%|1242.5 (1224–1261) -17.9% **clear**|1295 (1180–1410) -14.4%|
|leader: propose to delivered p50 (ms)|206.44 (185.737–227.142)|219.477 (180.747–258.207) +6.3%|208.207 (174.447–241.967) +0.9%|180.526 (178.212–182.84) -12.6% **clear**|181.093 (179.494–182.692) -12.3% **clear**|220.762 (171.45–270.074) +6.9%|
|leader: propose to delivered p95 (ms)|433.757 (370.695–496.82)|694.163 (334.195–1054.13) +60.0%|427.159 (359.965–494.352) -1.5%|387.913 (344.713–431.112) -10.6%|345.046 (341.063–349.028) -20.5% **clear**|633.076 (368.357–897.795) +46.0%|
|follower: pre-prepare to delivered p50 (ms)|131.029 (122.063–139.994)|146.928 (120.532–173.323) +12.1%|144.392 (120.45–168.334) +10.2%|120.304 (120.045–120.563) -8.2% **clear**|118.309 (114.882–121.736) -9.7% **clear**|150.683 (116.391–184.975) +15.0%|
|leader: prepare quorum arrived to counted p50 (ms)|0.706 (0.039–1.373)|0.041 (0.019–0.063) -94.2%|0.1375 (0.049–0.226) -80.5%|0.036 (0.022–0.05) -94.9%|0.1085 (0.035–0.182) -84.6%|0.8385 (0.009–1.668) +18.8%|
|leader: commit quorum arrived to verified and counted p50 (ms)|9.839 (7.345–12.333)|10.667 (7.701–13.633) +8.4%|7.5245 (5.871–9.178) -23.5%|6.6935 (5.812–7.575) -32.0%|7.355 (5.854–8.856) -25.2%|8.837 (5.826–11.848) -10.2%|
|follower: prepare quorum arrived to counted p50 (ms)|2.2245 (1.227–3.222)|2.5895 (0.829–4.35) +16.4%|3.973 (1.274–6.672) +78.6%|2.1605 (1.48–2.841) -2.9%|1.507 (1.065–1.949) -32.3%|3.8795 (1.497–6.262) +74.4%|
|follower: commit quorum arrived to verified and counted p50 (ms)|12.215 (10.17–14.26)|11.9815 (8.815–15.148) -1.9%|16.1205 (10.271–21.97) +32.0%|9.6125 (9.1–10.125) -21.3% **clear**|9.6115 (8.576–10.647) -21.3%|14.943 (9.91–19.976) +22.3%|
|client latency p50 (s)|1.8615 (1.574–2.149)|1.9565 (1.395–2.518) +5.1%|1.945 (1.6–2.29) +4.5%|1.4975 (1.451–1.544) -19.6% **clear**|1.581 (1.47–1.692) -15.1%|1.63 (1.379–1.881) -12.4%|
|view changes (most on one orderer)|0 (0–0)|0 (0–0)|0 (0–0)|0 (0–0)|0 (0–0)|0 (0–0)|

### blocks/s kept when the cluster grows (medians)

| build | depth | 4 | 8 | 16 | 8 of 4 | 16 of 8 | 16 of 4 |
|---|---:|---:|---:|---:|---:|---:|---:|
| p1base | 1 | 11.735 | 11.04 | 9.195 | 94.1% | 83.3% | 78.4% |
| p1base | 4 | 41.305 | 34.56 | 13.815 | 83.7% | 40.0% | 33.4% |
| p1all | 1 | 11.405 | 11.02 | 9.02 | 96.6% | 81.9% | 79.1% |
| p1all | 4 | 43.555 | 33.965 | 12.75 | 78.0% | 37.5% | 29.3% |
