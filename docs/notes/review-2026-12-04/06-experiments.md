# 06. 성능 실험 검토 (질문 34~42)

작성일 2026-12-04. 심사자(SCIE 저널 referee) 관점의 비판적 검토다. 코드, 빌드, 벤치마크는 실행하지 않았고 저장된 결과만 읽었다.

읽는 법:

- 수치는 전부 `results/` 의 README 표나 원시 `summary.json` 에서 옮겼다. 직접 계산한 것은 인용한 두 수의 비율뿐이고 식을 함께 적었다.
- 링크는 `/Users/liam/Desktop/smartbft` 기준 상대 경로다.
- 판정 표기: **측정됨** / **부분 측정** / **미측정**. 확인하지 못한 것은 **미확인**.

출처 약칭:

| 약칭 | 파일 | 내용 |
|---|---|---|
| L1 | [first-trend/README.md](SmartBFT_Pipeline/results/2026-11-04-first-trend/README.md) | 라이브러리 1차. 단일 프로세스, 인메모리 네트워크 |
| L2 | [second-bench/README.md](SmartBFT_Pipeline/results/2026-11-05-second-bench/README.md) | 라이브러리 2차. 노드별 프로세스, 127.0.0.1 TCP |
| L3 | [third-bench/README.md](SmartBFT_Pipeline/results/2026-12-03-third-bench/README.md) | 라이브러리 3차. PR #9 뒤 재측정, N 스윕, 세 바이너리 크래시 |
| F1 | [fabric-first/README.md](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md) | Fabric 1차. Docker Compose + netem + Caliper |
| F2 | [fabric-second/README.md](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md) | Fabric 2차. 확인 셀(A)과 수정 뒤 재측정(B) |

## 먼저 결론

1. "원본 대비" 비교는 수행됐지만 얇다. 진짜 원본 이미지(`base`)와 제안 코드를 정상 구간에서 맞댄 것은 Fabric 의 **셀당 1회, 40 s** 측정뿐이다. 3회 반복한 배율(3.83×, 3.98×)은 원본이 아니라 **포크 코드의 W=1** 이 분모다. 라이브러리 처리량 매트릭스에는 원본 바이너리가 한 번도 들어가지 않았다.
2. 처리량 이득은 **MaxMessageCount 10** 이라는 조건에 묶여 있다. 블록을 100건으로 키우면 0.95×~1.26×, 500건이면 차이가 없다. 저자 스스로 그렇게 적었다([F2 A1](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md)).
3. 전 측정이 노트북 1대에서 이루어졌고 약 700 tx/s, 60~64 blocks/s 의 호스트 상한이 여러 셀의 값을 정한다.
4. 반복 회수는 1~4회, 신뢰구간과 검정은 없다. 같은 조건의 반복 편차가 최대 27 % 다.
5. Fabric 에서 W=8, RTT 10·200 ms, orderer 7·10·13대, 자원 사용량, Byzantine 장애는 **미측정**이다.
6. adaptive batch 와 adaptive depth 는 "이긴" 측정이 없다.

---

## 34. 원본 대비 비교는 실제로 수행됐는가

판정: **부분 측정**.

### 수준별, 비교군별 정리

| 수준 | 비교 | 원본의 정체 | 조건 | 반복 | 판정 | 출처 |
|---|---|---|---|---|---|---|
| 라이브러리 처리량 | W=1 대 W=2/4/8(/16) | **원본 바이너리 없음.** 포크 코드의 W=1 | N=4, RTT 0/50/100/200, K=1024 | 셀당 1회, 15 s | 부분 측정 | [L3 "W × RTT"](SmartBFT_Pipeline/results/2026-12-03-third-bench/README.md), [L2 "TPS"](SmartBFT_Pipeline/results/2026-11-05-second-bench/README.md), [L1 "결과"](SmartBFT_Pipeline/results/2026-11-04-first-trend/README.md) |
| 라이브러리 리더 크래시 | baseline / upstream / fork W=1 / fork W=4 | `baseline` 태그 32a628d6, upstream main 46d5d10f | RTT 50, K=256, 관측 35 s | 3회 | 측정됨 | [L3 "리더 크래시"](SmartBFT_Pipeline/results/2026-12-03-third-bench/README.md) |
| Fabric 정상 구간 | `base` 대 `pipe` W=1/2/4 | upstream main 98dc3b24ff + SmartBFT v1.0.2 | RTT 20/50/100, MaxMessageCount 10, backlog 400 | **셀당 1회**, 40 s | 부분 측정 | [F1 §1](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md) |
| Fabric 정상 구간 RTT 0 | `base` 대 `pipe` W=1/2/4 | 같음 | 1차 실행분 | 1회 | 부분 측정 | [F1 §1](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md) |
| Fabric 블록 크기 교차 | `pipe` W=1 대 `pipe` W=4 | **`base` 없음** | RTT 50/100, MaxMessageCount 10/100 | 3회 | 부분 측정 | [F2 A1](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md), [matrix3.sh](SmartBFT_Pipeline/bench/fabric/matrix3.sh) |
| Fabric 고정 속도 지연 | `pipe` W=1 대 `pipe` W=4 | **`base` 없음** | RTT 100, MaxMessageCount 100, 100/300/500 tx/s | 1회 | 부분 측정 | [F2 A2](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md) |
| Fabric 리더 크래시 | `base` / `exp`(W=1+재전송) / `pipe` W=4 | 같음 | RTT 20, 90 s | 3회(유효 조건) + 2회(인공물 조건) | 측정됨 | [F2 A3](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md), [F1 §3](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md) |
| Fabric 팔로워 크래시·재합류 | `base` 대 `pipe` W=4, 수정 전후 | 같음 | RTT 20, 90 s | 셀당 1~3회 | 부분 측정 | [F1 §4](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md), [F2 A4, B1](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md) |
| Fabric 최종 코드(`fix`) 대 `base` | — | — | 정상 구간 | 0회 | **미측정** | [F2 B5](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md) 는 `fix` 대 `pipe` 다 |

### 지적

- **3회 반복한 대표 배율은 원본 대비가 아니다.** [F2 A1](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md) 의 3.83× (422.3 / 110.2) 와 3.98× (228.6 / 57.4) 는 `pipe` 이미지의 W=1 을 분모로 쓴다. 원시 `summary.json` 의 `variant` 도 전부 `pipe` 다(예: [mmc10-rtt50-w1-1/summary.json](SmartBFT_Pipeline/results/2026-12-04-fabric-second/cells/mmc10-rtt50-w1-1/summary.json)). 원본 대비 배율(2.54×, 3.77×, 4.18×)은 [F1 §1](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md) 의 1회 측정이다.
- **"W=1 은 baseline 과 같다" 도 1회씩이다.** 근거는 240.9 대 242.4, 111.4 대 108.9, 58.0 대 55.9 TPS([F1 요약](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md)). 저자가 같은 호스트에서 "10 % 아래의 차이는 주장하지 않는다" 고 적었으므로([F2 A1](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md)) 이 동등성은 "10 % 안에서 구별되지 않는다" 이상이 아니다.
- **최종 코드가 원본과 비교된 적이 없다.** `base` 와 맞댄 `pipe` 는 포크 3985d775 이고([F1 환경](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md)), 그 뒤 PR #13~#16 이 들어간 `fix`(SmartBFT 69c93043)는 `pipe`(e9bb140a)하고만 비교됐다([F2 B5](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md)). 논문이 보고할 시스템은 `fix` 인데 원본 대비 수치는 두 세대 전 이미지의 것이다.
- **두 수준의 "원본" 이 서로 다른 커밋이다.** 라이브러리 벤치의 원본은 `baseline` 태그(32a628d6)이고 Fabric `base` 는 SmartBFT v1.0.2 를 쓴다([fabric/go.mod](fabric/go.mod) 17행). `SmartBFT` 저장소에서 v1.0.2 는 `baseline` 태그의 조상이며 같은 커밋이 아니다(`git merge-base --is-ancestor v1.0.2 baseline` 으로 확인). 논문은 "원본" 을 하나로 정의하고 두 수준에 같은 것을 써야 한다.
- **포크의 W=1 이 한동안 원본과 달랐다.** 배치 예약 결함은 깊이 1 에서도 재현됐고([reservation-control/README.md](SmartBFT_Pipeline/results/2026-12-03-reservation-control/README.md)), 저자의 11라운드 검토도 이 기간을 논문에 밝혀야 한다고 적었다([decisions-2026-12-04.md](SmartBFT_Pipeline/docs/notes/decisions-2026-12-04.md)). "W=1 = 원본" 을 측정이 아니라 코드 주장으로 대신할 수 없는 이유다.
- 라이브러리에서 원본 바이너리의 정상 처리량으로 볼 수 있는 값은 크래시 셀의 "크래시 전 TPS" 열뿐이다(baseline 608 / 610 / 580, fork W=1 610 / 590 / 590, [L3 "리더 크래시"](SmartBFT_Pipeline/results/2026-12-03-third-bench/README.md)). 부수적인 값이고 측정 구간은 READY 뒤 5 s 다.
- 같은 열에서 fork W=4 는 744 / 725 / 746 이다. 이 구성(K=256, 클라이언트가 네 노드에 라운드로빈 제출)에서 W=4 는 baseline 의 약 1.2배(744 / 608 = 1.22)에 그친다. 4배가 아닌 이유는 README 에 설명이 없다(**미확인**).

---

## 35. 실험 환경

### 라이브러리 벤치 (L2, L3)

| 항목 | 값 | 출처 |
|---|---|---|
| 하드웨어 | Apple M1 Pro 10 CPU, 16 GB, 노트북 1대 | [L3 환경](SmartBFT_Pipeline/results/2026-12-03-third-bench/README.md) |
| OS | macOS 15.7.3 (Darwin 24.6.0) | [L2 환경](SmartBFT_Pipeline/results/2026-11-05-second-bench/README.md) |
| Go | go1.27.3 darwin/arm64 | 같음 |
| 코드 | L1: 포크 323db6b2, L2: 포크 18fad70c, L3: baseline 32a628d6 / upstream 46d5d10f / fork 761e7d46 | 각 README 환경 절 |
| 노드 | N=4 (N 스윕은 4/7/10), 노드 하나 = OS 프로세스 하나, `GOMAXPROCS=2` (N 스윕은 1) | [L3 환경](SmartBFT_Pipeline/results/2026-12-03-third-bench/README.md) |
| 네트워크 | 127.0.0.1 TCP, 링크별 FIFO, 송신 측 편도 지연 RTT/2. 손실·지터·대역폭 제한 없음 | 같음 |
| WAL | **인메모리** | 같음 |
| 부하 | closed-loop K=1024 워커(리더 프로세스 안에서 로컬 제출), 요청 64 B | [L2 환경](SmartBFT_Pipeline/results/2026-11-05-second-bench/README.md) |
| 배치 | `RequestBatchMaxCount=50`, `RequestBatchMaxInterval=50ms` (전 셀 고정) | 같음 |
| 기타 설정 | `LeaderRotation=false`, `RequestPoolSize=20000`, `ViewChangeTimeout=60s` 등. 크래시 셀은 `-vc-timers` | 같음 |
| 실행 길이 | 워밍업 30 결정 뒤 15 s. 크래시 셀 관측 35~40 s | [L3 환경](SmartBFT_Pipeline/results/2026-12-03-third-bench/README.md) |
| 반복 | 셀당 1회. 크래시 3회(L3). RTT 0 은 1회 재실행 | 같음 |
| 측정 위치 | 리더(노드 1)의 Deliver | [L2 환경](SmartBFT_Pipeline/results/2026-11-05-second-bench/README.md) |

기록의 흠: L1 은 OS 를 "macOS 14.6 (Darwin 24.6.0)" 으로, L2·L3 은 "macOS 15.7.3 (Darwin 24.6.0)" 으로 적었다. 같은 Darwin 버전에 OS 이름이 둘이다. 어느 쪽이 맞는지 **미확인**.
노드별 로그와 원시 JSON 은 저장소에 없다. CSV 와 README 만 남겼다([L2 실행](SmartBFT_Pipeline/results/2026-11-05-second-bench/README.md)).

### Fabric 벤치 (F1, F2)

| 항목 | 값 | 출처 |
|---|---|---|
| 하드웨어 | Apple M1 Pro 10 코어. 모든 컨테이너가 한 호스트 | [F1 환경](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md) |
| Docker | Docker Desktop 29.2.0 (CPU 10, 메모리 8.2 GB) | 같음 |
| 호스트 OS, VM 커널 | Fabric README 에 없음 | **미확인** |
| Fabric (원본) | upstream main 98dc3b24ff + SmartBFT v1.0.2. 이미지 `base` | [F1 환경](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md) |
| Fabric (제안) | 포크 686bc74d81 / 69dccf947a / 710084e762 (`pipe` 3세대), 523f5eee5b (`fix`) | [F1 환경](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md), [F2 B](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md) |
| SmartBFT (제안) | f6903d8c → 3985d775 → e9bb140a → 69c93043 | 같음 |
| orderer 이미지 | `hyperledger/fabric-orderer:3.1` 에 orderer 바이너리만 교체 | [Dockerfile.orderer](SmartBFT_Pipeline/bench/fabric/docker/Dockerfile.orderer) |
| 빌드 Go 버전 | 기록 없음 | **미확인** |
| orderer | BFT 4대 (172.30.0.11~14), TLS 켬 | [F1 환경](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md), [compose.yaml](SmartBFT_Pipeline/bench/fabric/compose.yaml) |
| 조직·피어 | 애플리케이션 조직 1개, 피어 1대(`hyperledger/fabric-peer:3.1`, 원본 그대로), 보증 정책 `OR('Org1MSP.peer')` | [compose.yaml](SmartBFT_Pipeline/bench/fabric/compose.yaml), [configtx.yaml](SmartBFT_Pipeline/bench/fabric/config/configtx.yaml) |
| 채널·체인코드 | 채널 `bench`, CCaaS `kv` (매번 새 키에 쓰기, 값 64 B, 읽기 없음) | [F1 환경](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md) |
| 지연 주입 | netem. **orderer 사이에만** 방향마다 RTT/2. 클라이언트·피어에는 지연 없음. 손실·지터·대역폭 제한 없음 | [F1 환경, 한계](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md), [cell.sh](SmartBFT_Pipeline/bench/fabric/cell.sh) |
| 부하 생성기 | Caliper 0.6.0, 워커 4, `fixed-load` 백로그 400(닫힌 고리). 일부 셀만 `fixed-rate` | [F1 환경](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md), [caliper/](SmartBFT_Pipeline/bench/fabric/caliper) |
| 배치 설정 | BatchTimeout 1 s, MaxMessageCount 10 (일부 셀 100, 500), AbsoluteMaxBytes 10 MB, PreferredMaxBytes 2 MB | [F1 환경](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md), [F2 A1](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md) |
| SmartBFT 옵션 | RequestBatchMaxInterval 50 ms, RequestForwardTimeout 2 s, ViewChangeTimeout 20 s, LeaderHeartbeatTimeout 10 s, RequestPoolSize 2000 | [F1 환경](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md) |
| 실행 길이 | 정상 셀 40 s, 크래시 셀 90 s. 셀마다 네트워크를 새로 띄움. 워밍업 라운드 없음(Caliper 라운드 1개) | [F1 실행, 한계](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md) |
| 반복 | 셀당 1~4회 | [F1 한계](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md), [F2 B 의 한계](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md) |
| 컨테이너 자원 제한 | 없음(약한 팔로워 셀의 `CPUS4` 만 예외). CPU 고정(pinning) 없음 | [compose.yaml](SmartBFT_Pipeline/bench/fabric/compose.yaml) |
| orderer 저장소 | compose 에 원장·WAL 용 볼륨이 없다. 컨테이너 쓰기 계층에 쓴다 | [compose.yaml](SmartBFT_Pipeline/bench/fabric/compose.yaml) |

환경에서 심사자가 문제 삼을 것:

- 조직 1개, 피어 1대, 보증 1건은 Fabric 의 실행·검증 비용을 최소로 만든 구성이다. 합의가 병목이 되도록 고른 환경이라는 뜻이다.
- 지연이 orderer 사이에만 있다. 실제 WAN 배치에서는 클라이언트→피어→orderer, orderer→피어 구간에도 지연이 있고 그만큼 종단 지연에서 합의가 차지하는 몫이 줄어든다.
- 워밍업이 없다. Caliper TPS 는 40 s 전체(시작 구간 포함)의 값이다. 한 셀에서 Caliper 는 220.3 TPS, orderer 로그의 가운데 80 % 구간은 238.6 tx/s 다([mmc10-rtt100-w4-2/summary.json](SmartBFT_Pipeline/results/2026-12-04-fabric-second/cells/mmc10-rtt100-w4-2/summary.json)). 두 지표가 8 % 어긋난다(238.6 / 220.3 = 1.08).

---

## 36. W=1, 2, 4, 8 의 TPS 와 합의 지연

### 라이브러리 (N=4, K=1024, 배치 50, 포크 761e7d46, 셀당 1회 15 s)

판정: **측정됨**(단, 1회씩이고 원본 바이너리가 아니다). 출처는 전부 [L3 "W × RTT"](SmartBFT_Pipeline/results/2026-12-03-third-bench/README.md).

TPS:

| W | RTT 0 | RTT 50 | RTT 100 | RTT 200 |
|---|---|---|---|---|
| 1 | 132,338 ※ | 613 | 317 | 160 |
| 2 | 182,325 ※ | 1,227 | 633 | 320 |
| 4 | 189,860 ※ | 2,386 | 1,253 | 640 |
| 8 | 225,189 ※ | 4,666 | 2,506 | 1,280 |

p50 / p99 지연 (ms):

| W | RTT 0 | RTT 50 | RTT 100 | RTT 200 |
|---|---|---|---|---|
| 1 | 6.9 / 17.0 | 1,642.3 / 1,724.1 | 3,169.3 / 3,329.3 | 6,130.2 / 6,437.2 |
| 2 | 4.7 / 17.4 | 819.4 / 908.0 | 1,576.2 / 1,740.2 | 3,095.7 / 3,475.4 |
| 4 | 4.2 / 20.8 | 419.0 / 511.7 | 788.1 / 985.8 | 1,549.3 / 1,868.3 |
| 8 | 3.8 / 15.6 | 245.8 / 269.9 | 468.9 / 480.7 | 921.5 / 998.8 |

- ※ 는 팔로워 sync 가 있었던 셀이다. RTT 0 의 sync 수는 809 / 271 / 117 / 82 이고 RTT 0 TPS 의 회차 간 흔들림은 ±10 % 다([L3 이상 징후](SmartBFT_Pipeline/results/2026-12-03-third-bench/README.md)).
- 배율: RTT 50 에서 W=8 은 7.61× (4,666 / 613), RTT 100 에서 7.91× (2,506 / 317), RTT 200 에서 8.00× (1,280 / 160). RTT 0 에서는 1.70× (225,189 / 132,338).
- **이 지연은 합의 지연이 아니다.** closed-loop 에서 요청이 대기열에 머문 시간을 포함한 값이고 README 도 "지연 ≈ K / TPS" 라고 적었다([L3 발견 A](SmartBFT_Pipeline/results/2026-12-03-third-bench/README.md)). 처리량의 다른 표현이므로 독립된 증거로 세면 안 된다. 라운드 단위의 합의 지연(pre-prepare→commit)은 `results/` 어디에도 표로 없다. **미측정**.
- RTT 100/200 셀은 같은 머신에서 Go 테스트가 도는 동안 측정됐고 다시 재지 않았다([L3 이상 징후](SmartBFT_Pipeline/results/2026-12-03-third-bench/README.md)).
- 같은 매트릭스의 한 세대 전 값([L2 "TPS"](SmartBFT_Pipeline/results/2026-11-05-second-bench/README.md))은 W=2 열 전부와 W=4·8 일부가 ※ 였고 W=2 가 W=1 과 거의 같았다(RTT 50: 727 대 603). PR #9 로 고친 뒤의 값이 위 표다. 즉 선형 배율은 결함 하나를 고친 뒤 1회 측정한 결과다.
- W=16 은 N 스윕(`GOMAXPROCS=1`)에서만 쟀다. N=4, RTT 50 에서 9,492 TPS, W=1 의 15.48× (9,492 / 613). K=1024 가 W × 배치 = 800 을 겨우 넘는 부하 상한이다([L3 "N 스윕"](SmartBFT_Pipeline/results/2026-12-03-third-bench/README.md)).

### Fabric (orderer 4대, MaxMessageCount 10, backlog 400, 셀당 1회 40 s)

판정: W=1, 2, 4 **부분 측정**(1회). **W=8 이상은 Fabric 에서 한 번도 측정되지 않았다**([F1 한계](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md)). 출처는 [F1 §1](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md).

Caliper TPS / 평균 지연 (s) / 블록 간격 중앙값 (ms):

| 빌드, W | RTT 0 (1차) | RTT 20 | RTT 50 | RTT 100 |
|---|---|---|---|---|
| base, 1 | 584.8 / – / – | 242.4 / 1.19 / 39 | 108.9 / 2.53 / 86 | 55.9 / 4.81 / 168 |
| pipe, 1 | 587.2 / – / – | 240.9 / 1.20 / 39 | 111.4 / 2.36 / 86 | 58.0 / 4.61 / 167 |
| pipe, 2 | 577.1 / – / – | 452.6 / 0.54 / 22 | 223.0 / 1.28 / 46 | 118.3 / 2.36 / 99 |
| pipe, 4 | 576.2 / – / – | 615.6 / 0.36 / 10 | 410.6 / 0.61 / 18 | 233.7 / 1.20 / 26 |
| pipe, 8 | 미측정 | 미측정 | 미측정 | 미측정 |

- RTT 0 열의 지연과 블록 간격은 표에 넣지 않았다. 1차 실행은 블록 간격을 기록하지 않았다([F1 한계](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md)).
- RTT 0 에서는 W 가 아무것도 바꾸지 않는다(576~587 TPS). 호스트 상한이다.
- RTT 20 의 W=4 (615.6 TPS, 64.17 blocks/s)도 호스트 상한이고 README 가 "2.54× 는 프로토콜이 아니라 호스트가 정한 값" 이라고 적었다.
- RTT 100 의 W=4 배율 4.18× (233.7 / 55.9)는 깊이 4 의 이론 상한 4 를 넘는다. 분모를 pipe W=1 로 바꾸면 4.03× (233.7 / 58.0), orderer blocks/s 로 바꾸면 4.06× (24.15 / 5.95)다. 이론값을 넘는 배율은 1회 측정의 잡음이 최소 4 % 라는 증거다.
- Fabric 의 "지연" 은 Caliper 의 종단 평균 지연이다(보증, 순서화, 피어 검증·커밋 포함). 백분위는 없다. 평균·최대·최소뿐이다. 합의 한 라운드의 지연에 가장 가까운 것은 블록 간격 중앙값이다.
- 3회 반복이 있는 것은 RTT 50/100 의 pipe W=1 과 W=4 뿐이다: 110.2 (106.6~112.6) 대 422.3 (418.9~426.0), 57.4 (57.2~57.5) 대 228.6 (220.3~237.5) ([F2 A1](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md)). W=2 는 반복이 없다.
- 4회 반복(RTT 20): pipe W=1 중앙값 233.4, pipe W=4 중앙값 580.8 ([F2 B5](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md)). 580.8 / 233.4 = 2.49×. 역시 호스트 상한에 닿은 값이다.

---

## 37. RTT 0, 10, 50, 100, 200 ms 에서의 처리량

| RTT ms | 라이브러리 N=4 (`GOMAXPROCS=2`) | 라이브러리 N 스윕 (`GOMAXPROCS=1`) | Fabric |
|---|---|---|---|
| 0 | 측정됨. 단 CPU 한계 영역, 전 셀 ※, ±10 % | 측정됨 (N=4/7/10) | 부분 측정. 1회, 호스트 상한 |
| 10 | **미측정** | 측정됨 (N=4/7/10) | **미측정** |
| 20 | 미측정 | 미측정 | 측정됨(요청 범위 밖의 RTT) |
| 50 | 측정됨 | 측정됨 (N=4/7/10) | 측정됨 |
| 100 | 측정됨(다른 작업과 겹친 채 1회) | 미측정 | 측정됨 |
| 200 | 측정됨(다른 작업과 겹친 채 1회) | 미측정 | **미측정** |

값은 36절의 표와 38절의 표에 있다. 추가로:

- 라이브러리 RTT 10 은 `GOMAXPROCS=1` 구성에서만 있다. N=4 에서 W=1/2/4/8/16 이 2,433 / 4,760 / 9,373 / 19,220 / 36,585 TPS ([L3 "N=4 (GOMAXPROCS=1)"](SmartBFT_Pipeline/results/2026-12-03-third-bench/README.md)). W=16 은 W=1 의 15.04× (36,585 / 2,433).
- Fabric 의 RTT 축은 0, 20, 50, 100 이다. 논문이 0/10/50/100/200 축을 쓰려면 10 과 200 을 새로 재야 한다.
- Fabric RTT 0 은 지연을 뒤늦게 넣던 1차 실행분에서만 쟀다. 지연이 없으니 gRPC 창 인공물과 무관하다는 것이 저자의 설명이고 타당하지만, 반복이 없고 2차 조건에서 다시 재지 않았다([F1 §1](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md)).
- **1차 실행의 RTT > 0 셀은 전부 무효다.** 지연을 gRPC 연결 뒤에 넣어 흐름 제어 창이 64 KB 에 묶였다. RTT 100, W=4 가 152.3 TPS 로 나왔고 지연을 먼저 넣은 재측정은 233.7 TPS 다([F1 §2](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md)). 측정 방법 하나가 결과를 35 % 깎았다는 뜻이다(152.3 / 233.7 = 0.65). 실제 배치에서 연결이 맺어진 뒤 경로 지연이 바뀌면 같은 현상이 생길 수 있는데 이 점은 다뤄지지 않았다.
- RTT 가 0 에 가까울수록 이득이 사라진다는 것이 두 수준 공통의 결과다. LAN 배치(Fabric 의 흔한 배치)에서의 이득은 이 자료로 주장할 수 없다.

---

## 38. orderer 4, 7, 10, 13대

| 노드 수 | 라이브러리 | Fabric |
|---|---|---|
| 4 | 측정됨 | 측정됨 |
| 7 | 부분 측정 (RTT 0/10/50, `GOMAXPROCS=1`, 1회) | **미측정** |
| 10 | 부분 측정 (같음. RTT 0 은 코어 포화) | **미측정** |
| 13 | **미측정** | **미측정** |

라이브러리 N 스윕 TPS, W=1/2/4/8/16 순 ([L3 "N=4", "N=7", "N=10"](SmartBFT_Pipeline/results/2026-12-03-third-bench/README.md)):

| N | RTT 0 | RTT 10 | RTT 50 |
|---|---|---|---|
| 4 | 124,712 / 138,727 / 184,022 / 193,399 / 198,682 | 2,433 / 4,760 / 9,373 / 19,220 / 36,585 | 613 / 1,220 / 2,413 / 4,799 / 9,492 |
| 7 | 75,164 / 102,361 / 124,100 / 114,448 / 141,289 | 2,550 / 5,100 / 10,032 / 19,554 / 36,510 | 607 / 1,193 / 2,320 / 4,560 / 9,279 |
| 10 | 51,041 / 74,475 / 88,168 / 97,163 / 96,575 | 2,283 / 4,892 / 10,200 / 19,796 / 36,149 | 556 / 1,113 / 2,240 / 4,427 / 8,800 |

- N=7, RTT 0 에서 W=8 (114,448)이 W=4 (124,100)보다 낮다. README 는 "1회 측정의 흔들림" 이라고 했다. 단조 증가가 깨진 셀을 반복 없이 흔들림으로 처리한 것이다.
- N=10 은 프로세스 10개가 코어 10개를 다 쓴다. RTT 0 의 N=10 값은 "상한이 아니라 하한" 이라고 저자가 적었다([L3 이상 징후](SmartBFT_Pipeline/results/2026-12-03-third-bench/README.md)). 즉 N 에 따른 처리량 감소(W=1: 124,712 → 75,164 → 51,041)에는 프로토콜의 N² 비용과 호스트 포화가 섞여 있다.
- N=7, W=4, RTT 0 셀에서 `dropped` 5 가 있었다.
- N 스윕은 `GOMAXPROCS=1` 이라 N=4 본 매트릭스(`GOMAXPROCS=2`)와 직접 비교할 수 없다.
- RTT 10/50 에서 N 이 처리량을 거의 바꾸지 않는다는 결과는, 이 하네스에 대역폭 제한과 디스크 WAL 이 없고 요청이 64 B 라는 점을 감안해 읽어야 한다. 메시지 수가 N² 로 느는 비용이 드러날 조건이 아니다.
- Fabric 은 orderer 4대 구성 하나뿐이다. "N 에 대한 확장성" 은 Fabric 수준에서 주장할 근거가 없다.

---

## 39. 네 가지 구성 비교 (원본 / 파이프라이닝만 / adaptive batch 만 / 둘 다)

판정: **부분 측정**. 2×2 로 설계된 실험이 아니고, 네 칸이 서로 다른 이미지·다른 날에 측정됐다.

MaxMessageCount 100, RTT 20, backlog 400 (포화 부하), Caliper TPS:

| 구성 | 이미지 `base` | 이미지 `pipe` (수정 전) | 이미지 `fix` (수정 뒤) |
|---|---|---|---|
| 원본 (W=1, 정적) | **미측정** | 624.9 (1회) | 미측정 |
| 파이프라이닝만 (W=4, 정적) | 해당 없음 | 685.3, 759.7 | 713.4, 622.8 |
| adaptive batch 만 (W=1) | 해당 없음 | 661.9 (1회) | 689.9 (1회) |
| 둘 다 (W=4 + adaptive) | 해당 없음 | 480.9, 531.3, 487.0 | 702.1, 696.7 |

출처: [F1 §8](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md), [F2 B2](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md).

고정 속도 50 tx/s (MaxMessageCount 100, RTT 20, W=4 만):

| 구성 | TPS | 평균 지연 s | 출처 |
|---|---|---|---|
| W=4 정적 (`pipe`) | 50.0 | 0.09 | [F1 §8](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md) |
| W=4 adaptive (`pipe`, 2회) | 50.0 | 0.06, 0.06 | 같음 |
| W=4 adaptive (`fix`) | 50.0 | 0.07 | [F2 B2](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md) |
| W=1 정적, W=1 adaptive, `base` | 미측정 | 미측정 | — |

지적:

- **"원본" 칸에 진짜 원본이 없다.** MaxMessageCount 100 에서 `base` 이미지는 한 번도 돌지 않았다. 분모로 쓸 수 있는 것은 `pipe` 의 W=1 (624.9, 1회)뿐이다.
- **네 칸이 같은 이미지에서 나온 조합이 없다.** `fix` 에는 W=1 정적 셀이 없다. `pipe` 의 "둘 다" 칸은 결함이 있던 시기의 값이다.
- **포화 부하 한 점뿐이다.** 네 칸 모두 약 700 tx/s 의 호스트 상한 근처다. 저자도 "adaptive 가 정적보다 빠르다는 측정은 아니다. 뒤지지 않게 된 것까지" 라고 적었다([F2 B2](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md)). 같은 조건의 정적 W=4 두 셀이 713.4 와 622.8 로 벌어지는데(713.4 / 622.8 = 1.15) 이 폭이 구성 간 차이보다 크다.
- **제안이 진 결과가 있다.** 수정 전 "둘 다" 는 480.9~531.3 TPS 로 "파이프라이닝만" 685.3~759.7 에 뒤졌다. 블록당 약 9 tx 로 쪼그라들었다([F1 §8](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md)). 원인은 지연 가드 G2 의 제어 법칙이었고, 가드를 끈 일회용 이미지에서 678.8 TPS 로 돌아왔다([F2 A5](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md)). 수정 뒤 값은 2회다.
- adaptive batch 가 W=1 에서 앞선다는 값(661.9 대 624.9, 1.06×)은 1회씩이고 이 호스트의 편차(10 % 이상) 안이다. 이득으로 쓸 수 없다.
- adaptive batch 의 지연 이득으로 볼 수 있는 유일한 값은 50 tx/s 에서의 0.09 s 대 0.06~0.07 s 다. 1~2회이고 W=1 대조군이 없다.
- 부하가 변하는 조건(버스트, 단계적 증가)은 **미측정**이다. adaptive 기법의 존재 이유가 부하 변화인데 정상 상태 두 점(포화, 50 tx/s)만 쟀다.
- RTT 는 20 ms 한 점이다. MaxMessageCount 10 에서는 adaptive batch 를 재지 않았다.
- 라이브러리 하네스에서는 adaptive batch 와 adaptive depth 의 성능 측정이 `results/` 에 없다. **미측정**.
- adaptive depth 는 네 가지 구성에 들어 있지 않지만 같은 문제가 있다. 이득을 보인 셀이 없다(느린 팔로워: 420.1, 423.1 대 459.6. cpu 0.6: 533.8 대 574.0. cpu 0.3: 479.1 대 462.8 이지만 두 셀 다 중복 순서화로 오염)([F1 §5](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md)).

---

## 40. CPU, 메모리, 네트워크, WAL 기록 비용

판정: 네 항목 모두 **미측정**. 표나 원시 기록이 `results/` 에 없다.

| 항목 | 상태 | 있는 것(간접 증거) |
|---|---|---|
| CPU 사용량 | 미측정 | 호스트 상한이 약 60~64 blocks/s, 약 700 tx/s 라는 관찰([F1 한계](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md), [F2 A1](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md)). 어느 컨테이너가 포화했는지는 프로파일이 없다(**미확인**). 약한 팔로워 셀: orderer4 를 0.3 코어로 묶으면 34번째 블록에서 탈락, 0.6 코어면 끝까지 따라옴(574.0 TPS)([F1 §5](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md)). 라이브러리 RTT 0 이 "CPU 한계 영역" 이라는 서술([L3 발견 A](SmartBFT_Pipeline/results/2026-12-03-third-bench/README.md)) |
| 메모리 | 미측정 | Docker 전체 한도 8.2 GB 라는 환경 기록뿐. PR #16 이 처리 완료 요청 ID 의 기억 범위를 늘렸는데 그 메모리 비용은 측정이 없다([F2 B](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md)) |
| 네트워크 사용량 | 미측정 | MaxMessageCount 10 에서 pre-prepare 한 개가 약 31 KB 라는 값([F1 환경](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md)). 중복 순서화로 블록의 tx 가 22~41 % 초과했다는 관찰([F1 §7](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md), 수정 뒤 0, [F2 B3](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md)). 바이트 수, 메시지 수, 재전송량은 없다 |
| WAL 기록 비용 | 미측정 | 라이브러리 벤치는 전부 **인메모리 WAL** 이라 설계상 WAL 비용이 빠져 있다([L3 환경](SmartBFT_Pipeline/results/2026-12-03-third-bench/README.md)). Fabric 은 디스크 WAL 을 쓰지만 기록 수, 바이트, fsync 지연을 재지 않았다. WAL append 지연 지표가 PR #2 로 코드에 있다고 [progress.md](SmartBFT_Pipeline/docs/progress.md) 에 적혀 있으나 그 값이 `results/` 에 없다 |
| Deliver 비용 | 부분 측정 | 결정당 12~13 µs (RTT 0), 60~130 µs (RTT 50/100). 1회, 단일 프로세스 하네스([L1 "읽기"](SmartBFT_Pipeline/results/2026-11-04-first-trend/README.md)) |

지적:

- 파이프라이닝은 진행 중인 제안을 W 개 유지한다. 메모리(보관 창), 네트워크(동시 전송량), WAL(레코드 수와 복구 시 재생량)이 W 에 따라 어떻게 느는지가 비용 쪽의 핵심 질문인데 숫자가 하나도 없다.
- 라이브러리의 선형 배율(W=16 에서 15배)은 WAL 이 메모리에 있을 때의 값이다. fsync 가 있는 디스크 WAL 에서 같은 배율이 나온다는 근거가 없다.
- Fabric 셀의 orderer 는 Docker Desktop VM 안 컨테이너 쓰기 계층에 쓴다([compose.yaml](SmartBFT_Pipeline/bench/fabric/compose.yaml)). 이 저장 경로의 fsync 특성은 실제 서버 디스크와 다를 수 있고 측정되지 않았다(**미확인**).
- `summary.json` 의 `warnings` 필드는 자원이나 이상 징후의 지표로 쓸 수 없다. 깨끗한 W=1 셀에서도 orderer 마다 트랜잭션 수와 같은 값이 나온다(4,596 대 성공 4,593, [mmc10-rtt50-w1-1/summary.json](SmartBFT_Pipeline/results/2026-12-04-fabric-second/cells/mmc10-rtt50-w1-1/summary.json)). 저장된 로그를 보면 broadcast 스트림이 닫힐 때마다 남는 `context canceled` 경고다.

---

## 41. Byzantine 장애, 리더 변경, 노드 재시작

| 시나리오 | 판정 | 수준 | 반복 |
|---|---|---|---|
| Byzantine 행동(이중 제안, 잘못된 서명·투표, 선택적 침묵, 검열) 아래의 처리량·복구 | **미측정** | — | 0 |
| 리더 크래시 → 뷰 체인지 | 측정됨 | 라이브러리, Fabric | 3회 + 3회(+ 인공물 조건 2회) |
| 팔로워 크래시(정지 시간) | 부분 측정 | Fabric | 셀당 1~3회 |
| 팔로워 재시작 뒤 재합류 | 부분 측정 | Fabric | 수정 전 5셀, 수정 뒤 3셀(각 1회) |
| 리더 재시작 | **미측정**(죽인 리더를 다시 띄우지 않는다, [F1 환경](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md)) | — | 0 |
| 느린 팔로워(추가 지연) | 부분 측정 | Fabric, 라이브러리(`GOMAXPROCS=1`) | 1~3회 |
| 약한 팔로워(CPU 제한) | 부분 측정 | Fabric | 1회씩 |
| 리더 로테이션 켠 상태 | **미측정**(`LeaderRotation=false`, [L2 환경](SmartBFT_Pipeline/results/2026-11-05-second-bench/README.md)) | — | 0 |
| 네트워크 분할, 손실, 지터 | **미측정** | — | 0 |
| 장애 중·복구 뒤 WAL 복구 시간 | **미측정** | — | 0 |

### 리더 크래시

라이브러리 (RTT 50, K=256, 관측 35 s, 3회, [L3 "리더 크래시", "발견 B"](SmartBFT_Pipeline/results/2026-12-03-third-bench/README.md)):

| 바이너리 | W | 35 s 안 복구 | 복구 시각 (T0+ms) | 뷰 시작 수 |
|---|---|---|---|---|
| baseline 32a628d6 | 1 | 1 / 3 | 30,446 | 6, 6, 5 |
| upstream 46d5d10f | 1 | 1 / 3 | 30,577 | 4, 6, 5 |
| fork 761e7d46 | 1 | 1 / 3 | 30,600 | 7, 5, 6 |
| fork 761e7d46 | 4 | 3 / 3 | 2,628 / 2,651 / 2,917 | 1, 1, 1 |

fork W=4 의 크래시 전 TPS 는 744 / 725 / 746, 복구 뒤 15 s TPS 는 613.40 / 616.60 / 640.67 (노드 3대)이다. W=1 의 "복구 뒤 15 s TPS 17.07" 은 관측 창이 모자라 채우지 못한 값이다.
2차 벤치의 같은 셀(1회)은 W=4 2,683 ms, W=1 약 30,564 ms 였다([L2 "리더 크래시 복구"](SmartBFT_Pipeline/results/2026-11-05-second-bench/README.md)).

Fabric (RTT 20, 90 s, 30 s 에 리더 kill, 3회, [F2 A3](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md)):

| 빌드 | W | Caliper TPS | 실패 | 뷰 체인지 | 크래시 뒤 첫 블록까지 s |
|---|---|---|---|---|---|
| base | 1 | 43.6 / 54.8 / 54.1 | 521 / 432 / 432 | 6 / 5 / 5 | 없음 / 97.1 / 96.9 |
| exp (W=1 + 재전송) | 1 | 205.1 / 208.1 / 205.5 | 0 / 0 / 0 | 1 / 1 / 1 | 10.83 / 10.96 / 10.94 |
| pipe | 4 | 483.7 / 480.8 / 480.1 | 0 / 0 / 0 | 1 / 1 / 1 | 10.87 / 10.90 / 10.82 |

1차(인공물 조건, 2회): base 는 31.79 s, 117.85 s (실패 439건) 멈췄고 exp 는 10.58, 10.56 s, W=4 는 9.56, 9.44 s ([F1 §3](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md)).

읽어야 할 것:

- **복구 시간 개선은 파이프라이닝의 효과가 아니다.** 깊이 1 에 재전송만 켠 `exp` 가 W=4 와 같은 시간에 복구한다. 저자도 "깊이는 복구 시간을 바꾸지 않는다. 복구를 가르는 것은 재전송이다" 라고 적었다. 논문이 이를 파이프라이닝의 장점으로 쓰면 귀인 오류다.
- **비교 대상인 원본이 결함으로 실패하고 있다.** baseline 의 30 s, 97 s 는 정상적인 뷰 체인지 비용이 아니라 뷰 시작 경쟁이라는 upstream 결함의 결과다([view-start-race/README.md](SmartBFT_Pipeline/results/2026-12-03-view-start-race/README.md)). 결함이 있는 원본과 비교해 얻은 "약 9배 빠른 복구" (97.1 / 10.87 = 8.9)는 제안의 기여가 아니라 버그 수정의 크기다.
- 30.5 s 가 되풀이되는 기전은 README 가 "추정" 이라고 표시했다(그 실행의 로그가 WARN 이상뿐).
- `exp` 는 "측정 전용" 빌드다([F1 환경](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md)). 포크 main(69c93043)의 재전송 타이머는 깊이가 1 보다 클 때만 켜진다([view.go](SmartBFT/internal/bft/view.go) 335행). 따라서 최종 코드의 W=1 은 원본과 같은 방식으로 실패한다(라이브러리 fork W=1: 1 / 3 복구). 최종 코드 W=1 의 Fabric 크래시 셀은 없다.
- Fabric 의 복구 시간 10.8~11.0 s 는 LeaderHeartbeatTimeout 10 s 가 정한 값이다. 타이머 설정을 하나만 썼으므로 "복구 시간" 은 설정의 함수 한 점이다.
- 복구 뒤 정상 처리량이 크래시 전 수준으로 돌아오는지(3대 구성의 정상 TPS)는 Fabric 에서 따로 표로 없다. Caliper TPS 는 90 s 전체 평균이다.

### 팔로워 크래시와 재합류

- 1차의 "W=1 은 약 11.4 s 멈추고 W=4 는 0.25~0.27 s" ([F1 §4](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md))는 **측정 방법의 효과로 정정됐다.** `docker kill` 이 주소를 없애 연결 시도가 응답 없이 기다린 것이다. 주소가 응답하게 하면 base 1.10 s, W=4 0.83 s 로 양쪽 다 멈추지 않고, 주소가 사라지는 고정 속도 조건에서는 W=4 도 12.39 s, 11.32 s 멈춘다([F2 A4](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md)). 유리해 보이던 결과가 하네스의 산물이었다는 사례다.
- 재합류: 수정 전에는 다섯 셀 모두(baseline 포함) 재시작한 orderer4 가 합의로 한 블록도 커밋하지 못했다(636 / 2132, 1534 / 4930, 327 / 1005, 521 / 1631, 865 / 2713). 수정 뒤 세 셀은 4470 / 4470, 1625 / 1625, 2714 / 2714 다([F2 B1](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md)). 조건마다 1회다.
- `fix-rejoin-rate300-w4` 는 **무효**다. 측정 중 같은 호스트에서 통합 테스트가 돌아 실패 1,884건, 최대 지연 24.3 s 가 나왔다. `-2` 로 다시 쟀다.
- 주소가 사라지는 조건의 11 s 정지는 수정 뒤에도 남아 있다(11.42 s, 11.33 s). Fabric cluster comm 의 문제이고 범위 밖이라는 것이 저자 입장이다. 실제 호스트 장애에서 생길 정지이므로 논문은 이를 숨기면 안 된다.

### 느린·약한 팔로워

- 느린 팔로워(orderer4 에 편도 100 ms 추가)는 어느 빌드에서도 따라오지 못한다. baseline 4 / 931, 수정 뒤 W=4 는 2회 중 1회 탈락(14 / 1909)([F2 B4](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md)). 저자가 "이번에 고치지 않았다" 고 적은 남은 한계다.
- `slow-follower-w4`, `-w4-2` 의 56.6, 53.0 TPS 는 피어가 블록을 느린 orderer4 에서 받아 생긴 값이고 프로토콜 수치가 아니다([F1 §5](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md)). 피어의 블록 출처는 실행마다 임의로 정해지고 하네스가 고정하지 못한다. 수정 뒤에도 같은 조건의 두 셀이 291.0 과 477.4 로 갈린다.
- 수정 전 W=4 는 뒤처진 orderer 가 전달한 요청이 다시 순서화되어 블록의 tx 가 22~41 % 초과했다([F1 §7](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md)). baseline 에는 없던 현상이고 높은 처리량에서만 드러났다. 수정 뒤 중복 0 ([F2 B3](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md)).

### Byzantine

성능 실험에는 Byzantine 행동이 하나도 없다. 위 장애는 전부 crash 또는 느림이다. BFT 합의의 성능 논문에서 "장애 아래의 처리량" 을 주장하려면 최소한 Byzantine 리더(제안 지연·보류, 이중 제안)와 Byzantine 팔로워(잘못된 투표, 선택적 침묵)가 있어야 한다. 기능 수준의 대조 실험([chained-control](SmartBFT_Pipeline/results/2026-12-03-chained-control/README.md), [config-barrier-control](SmartBFT_Pipeline/results/2026-12-03-config-barrier-control/README.md))은 성능 측정이 아니다.

---

## 42. 이득을 "합의 병목 제거" 에 귀속할 수 있는가

결론: **조건부로만 가능하다.** "블록 크기가 작게 묶여 있고 RTT 가 큰 조건에서, 라운드를 겹쳐 내보내는 만큼 처리량이 는다" 까지는 자료가 받친다. "원본의 합의 병목을 제거해 처리량을 올렸다" 는 일반 명제는 받치지 못한다.

### 귀속을 지지하는 통제

| 통제 | 내용 | 한계 |
|---|---|---|
| 같은 배치 설정 | `base` 와 `pipe` 가 같은 genesis (MaxMessageCount 10, BatchTimeout 1 s)를 쓴다([F1 환경](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md)). 블록당 tx 는 양쪽 다 10 | 그 설정이 원본에 불리한 값이다(아래) |
| 새 코드 W=1 대 원본 | 240.9 대 242.4, 111.4 대 108.9, 58.0 대 55.9 TPS. 블록 간격 중앙값도 같다(39, 86, 167~168 ms)([F1 §1](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md)) | 1회씩. 최종 이미지가 아님 |
| 라운드 시간이 RTT 로 설명됨 | W=1 블록 간격이 왕복 약 1.7~2회([F1 §1](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md)) | RTT 0 에서는 성립하지 않음 |
| 배율이 깊이를 따라감 | W=2 가 1.87~2.12×, W=4 가 2.54~4.18× | W=4@RTT 20 은 호스트 상한 |
| 블록 크기 교차 | MaxMessageCount 10/100/500 에서 W=1 대 W=4 ([F2 A1](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md)) | 이 통제가 오히려 이득이 사라짐을 보였다 |
| Deliver 가 병목이 아님 | 결정당 12~130 µs ([L1 "읽기"](SmartBFT_Pipeline/results/2026-11-04-first-trend/README.md)) | 1회, 단일 프로세스 |

### 교란 요인

1. **배치 크기가 가장 큰 교란이다.** 대표 수치는 MaxMessageCount 10 이다. 블록당 10건은 합의 한 라운드가 실어 나르는 양을 인위적으로 묶은 값이다. 같은 자료에서:
   - RTT 50, MaxMessageCount 100: W=1 665.4 대 W=4 635.4. 0.95× (635.4 / 665.4). 3회의 범위가 겹친다.
   - RTT 100, MaxMessageCount 100: 451.0 대 568.7. 1.26× (568.7 / 451.0). 범위는 겹치지 않지만 W=1 최대 469.5 와 W=4 최소 483.0 이 붙어 있다.
   - RTT 100, MaxMessageCount 500, backlog 2000 (1회): 710.8 대 722.8. 1.02× (722.8 / 710.8).
   
   즉 **운영자가 블록 크기를 키우면 원본이 같은 처리량을 낸다.** "병목 제거" 가 아니라 "작은 블록이라는 제약 아래에서의 우회" 다. 저자도 "1차의 2.5~4.2배는 MaxMessageCount 10 이라는 조건과 함께 써야 한다" 고 적었다([F2 A1](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md)). 그리고 이 교차 실험에도 `base` 이미지는 없다.
2. **라이브러리 벤치는 배치를 한 번도 바꾸지 않았다.** 전 셀이 배치 50 이다. W=1 에 배치 400 을 준 대조군이 없으므로 "W=8 의 7.6~8.0배" 는 "한 번에 8배 많이 내보냈다" 와 구별되지 않는다.
3. **호스트 상한.** RTT 0 전체, RTT 20 의 W=4, MaxMessageCount 100/500 의 전 셀이 약 700 tx/s, 60~64 blocks/s 에 걸린다. 상한에 걸린 셀에서는 두 구성이 같아 보이는 것이 당연하므로 "MaxMessageCount 100 에서 이득이 없다" 는 결론조차 확정이 아니다. 다중 호스트에서는 W=4 가 더 벌릴 수도, 그대로일 수도 있다. 어느 구성요소(Caliper 워커 4개, 피어의 보증·검증, orderer)가 상한을 만드는지 **미확인**.
4. **닫힌 고리, 고정 백로그.** backlog 400 에서 지연은 처리량의 역수다([F1 §1](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md)). 지연 감소(4.81 → 1.20 s)는 처리량 증가와 같은 사실의 다른 표현이다. 또 W=4 는 백로그 400 을 진행 중인 블록 넷이 나눠 가져 블록당 41~48건이 된다([F2 A1](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md)). 부하 생성기의 백로그 크기가 W=4 의 블록 크기를 정한 것이다. 열린 고리 측정은 [F2 A2](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md) 의 여섯 셀(RTT 100 한 점, 1회씩)뿐이다.
5. **gRPC·netem 인공물.** 지연을 넣는 시점 하나로 처리량이 152.3 과 233.7 로 갈렸다([F1 §2](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md)). 2차 조건(지연을 연결 전에 넣음)이 옳다는 판단은 타당하지만, 남은 인공물이 없다는 독립 검증은 없다. netem 은 대역폭 제한 없이 지연만 준다. 파이프라이닝은 동시 전송량을 W 배로 늘리므로 대역폭이 묶인 링크에서는 이득이 줄 수 있다. **미측정**.
6. **피어 쪽 병목.** 피어 1대가 임의의 orderer 에서 블록을 받는다. 그 orderer 가 느리면 Caliper TPS 가 56.6 까지 떨어진다([F1 §5, §6](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md)). 정상 셀에서도 Caliper TPS 는 "피어가 커밋한 속도" 이고 합의 속도가 아니다. 피어 검증이 병목이 되는 워크로드(보증 여러 건, MVCC 충돌, 큰 payload)에서는 합의를 빠르게 해도 종단 처리량이 늘지 않는다. 그 경계가 어디인지 재지 않았다.
7. **측정 구간의 설명되지 않은 멈춤.** 정상 fixed-load 셀의 orderer 로그에 0.8~1.4 s 의 블록 공백이 있다(예: 블록 간격 중앙값 27 ms 인 셀에서 최장 공백 1.416 s, [mmc10-rtt100-w4-2/summary.json](SmartBFT_Pipeline/results/2026-12-04-fabric-second/cells/mmc10-rtt100-w4-2/summary.json)). README 는 1.10 s, 0.83 s 를 "평소의 최장 공백" 이라고만 부른다([F2 A4](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md)). B5 에서는 부하 쪽이 0.5 s 멈춘 틈이 `fix` 셀에 몰렸고 "왜 그런지 밝히지 못했다" 고 적었다. 원인을 모르는 멈춤이 섞인 40 s 평균으로 5~10 % 차이를 논할 수 없다.
8. **지연 주입 범위.** 지연이 orderer 사이에만 있어 합의 라운드 시간이 전체 지연에서 차지하는 몫이 실제보다 크다.

### 그래서 쓸 수 있는 문장과 쓸 수 없는 문장

- 쓸 수 있다: "orderer 4대, RTT 50~100 ms, MaxMessageCount 10, 포화 부하에서 W=4 는 W=1 의 3.8~4.0배의 처리량을 낸다(3회, 단일 호스트)."
- 쓸 수 있다(약하게): "같은 속도에서 W=4 의 평균 지연이 0.09~0.19 s 낮다(RTT 100, MaxMessageCount 100, 1회씩)."
- 쓸 수 없다: "PipeBFT 는 Fabric 의 처리량을 4배 높인다." 블록 크기를 키운 원본과의 비교에서 이득이 사라진다.
- 쓸 수 없다: "합의 병목을 제거했다." 병목이 합의였다는 것은 MaxMessageCount 10 이라는 선택의 결과다.
- 쓸 수 없다: "리더 장애 복구가 9배 빠르다." 원본의 결함과 재전송의 효과다.

---

## 실험 현황표

| # | 실험 | 수준 | 판정 | 반복 | 주의 | 출처 |
|---|---|---|---|---|---|---|
| 1 | W × RTT (1차, 단일 프로세스) | 라이브러리 | 부분 측정 | 1 | RTT 0 무효(CPU 경합). 이후 하네스로 대체 | [L1](SmartBFT_Pipeline/results/2026-11-04-first-trend/README.md) |
| 2 | W × RTT (2차, 프로세스 분리) | 라이브러리 | 부분 측정 | 1 | 16셀 중 다수 ※. W>1 팔로워 이탈 결함. 첫 실행은 머신 절전으로 폐기 | [L2](SmartBFT_Pipeline/results/2026-11-05-second-bench/README.md) |
| 3 | W × RTT 0/50/100/200 (3차) | 라이브러리 | 측정됨 | 1 | 원본 바이너리 없음. RTT 100/200 은 Go 테스트와 겹침. RTT 0 ±10 % | [L3](SmartBFT_Pipeline/results/2026-12-03-third-bench/README.md) |
| 4 | RTT 0 재실행 | 라이브러리 | 측정됨 | 1 | 132,422 / 180,928 / 205,088 / 225,329 | [L3 "RTT 0 재실행"](SmartBFT_Pipeline/results/2026-12-03-third-bench/README.md) |
| 5 | 느린 팔로워 2대 (`GOMAXPROCS=1`) | 라이브러리 | 부분 측정 | 1 (+RTT 0 재실행) | RTT 0, 50 만 | [L3 "느린 팔로워 2 대"](SmartBFT_Pipeline/results/2026-12-03-third-bench/README.md) |
| 6 | N=4/7/10 × W 1~16 × RTT 0/10/50 | 라이브러리 | 부분 측정 | 1 | `GOMAXPROCS=1`. N=10 RTT 0 은 하한. N=13 없음 | [L3 "N 스윕"](SmartBFT_Pipeline/results/2026-12-03-third-bench/README.md) |
| 7 | 리더 크래시, 세 바이너리 | 라이브러리 | 측정됨 | 3 | 관측 35 s 라 W=1 의 2/3 는 "전달 없음" 으로 끝남 | [L3 "리더 크래시"](SmartBFT_Pipeline/results/2026-12-03-third-bench/README.md) |
| 8 | 디스크 WAL 에서의 처리량 | 라이브러리 | 미측정 | 0 | 전부 인메모리 WAL | — |
| 9 | 원본 바이너리의 W × RTT 처리량 | 라이브러리 | 미측정 | 0 | 크래시 전 TPS 열만 있음 | — |
| 10 | 정상 구간 base / W=1 / 2 / 4, RTT 20/50/100 | Fabric | 부분 측정 | 1 | 40 s. MaxMessageCount 10. W=4@RTT 20 은 호스트 상한 | [F1 §1](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md) |
| 11 | 정상 구간 RTT 0 | Fabric | 부분 측정 | 1 | 호스트 상한. 1차 실행분 | [F1 §1](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md) |
| 12 | 1차 실행 RTT > 0 셀 | Fabric | 무효 | 1 | gRPC 창 인공물 | [F1 §2](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md) |
| 13 | MaxMessageCount 10/100 × RTT 50/100, W=1/4 | Fabric | 측정됨 | 3 | `base` 없음. MaxMessageCount 100 은 편차 최대 27 % | [F2 A1](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md) |
| 14 | MaxMessageCount 500, backlog 2000 | Fabric | 부분 측정 | 1 | 호스트 상한 | [F2 A1](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md) |
| 15 | 고정 속도 100/300/500 tx/s 지연 | Fabric | 부분 측정 | 1 | RTT 100 한 점. 평균·최대만, 백분위 없음. `base` 없음 | [F2 A2](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md) |
| 16 | 리더 크래시 base / exp / W=4 | Fabric | 측정됨 | 3 (+2) | 차이는 재전송에서 옴. 복구 시간은 타이머 값 | [F2 A3](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md) |
| 17 | 팔로워 크래시 정지 시간 | Fabric | 부분 측정 | 1~3 | 1차 결론은 하네스 효과로 정정 | [F1 §4](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md), [F2 A4](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md) |
| 18 | 팔로워 재합류 (수정 전후) | Fabric | 부분 측정 | 조건당 1 | 무효 셀 1개 | [F2 A4, B1](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md) |
| 19 | 느린 팔로워 | Fabric | 부분 측정 | 1~3 | 피어 출처에 따라 값이 갈림. 탈락 남음 | [F1 §5](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md), [F2 B4](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md) |
| 20 | 약한 팔로워 (CPU 0.3 / 0.6) | Fabric | 부분 측정 | 1 | cpu 0.3 셀은 중복 순서화로 오염 | [F1 §5](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md) |
| 21 | adaptive depth | Fabric | 부분 측정 | 1~2 | 이득을 보인 셀 없음. 수정 뒤 재측정 없음 | [F1 §5](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md) |
| 22 | adaptive batch (포화, 50 tx/s) | Fabric | 부분 측정 | 1~3 | 수정 전에는 정적에 뒤짐. 수정 뒤 동률(상한) | [F1 §8](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md), [F2 A5, B2](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md) |
| 23 | `fix` 대 `pipe` A/B | Fabric | 측정됨 | 4 | 설명 안 된 부하 쪽 멈춤. 무효 셀 3개 | [F2 B5](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md) |
| 24 | `fix` 대 `base` 정상 구간 | Fabric | 미측정 | 0 | — | — |
| 25 | W=8 이상 | Fabric | 미측정 | 0 | — | [F1 한계](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md) |
| 26 | RTT 10, RTT 200 | Fabric | 미측정 | 0 | — | — |
| 27 | orderer 7 / 10 / 13 | Fabric | 미측정 | 0 | — | — |
| 28 | N=13 | 라이브러리 | 미측정 | 0 | — | — |
| 29 | 다중 호스트 | 둘 다 | 미측정 | 0 | "이 장비로 할 수 없었다" | [F2 B 의 한계](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md) |
| 30 | CPU / 메모리 / 네트워크 / WAL | 둘 다 | 미측정 | 0 | — | — |
| 31 | Byzantine 행동 | 둘 다 | 미측정 | 0 | — | — |
| 32 | 손실, 지터, 대역폭 제한 | 둘 다 | 미측정 | 0 | — | [F1 한계](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md) |
| 33 | 조직·피어 여러 개, 읽기·혼합 워크로드 | Fabric | 미측정 | 0 | 조직 1, 피어 1, 쓰기 전용 | [F1 한계](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md) |
| 34 | 리더 로테이션 켠 구성 | 둘 다 | 미측정 | 0 | — | — |
| 35 | 변하는 부하(버스트, 계단) | 둘 다 | 미측정 | 0 | adaptive 기법의 전제 조건 | — |

무효·오염으로 표시된 셀 목록:

| 셀 | 사유 | 출처 |
|---|---|---|
| L1 의 RTT 0 전체 | 단일 프로세스 CPU 경합 | [L1 "읽기"](SmartBFT_Pipeline/results/2026-11-04-first-trend/README.md) |
| L2 의 첫 전체 실행 | 머신 절전. 폐기 뒤 재실행 | [L2 "실행 중 사고"](SmartBFT_Pipeline/results/2026-11-05-second-bench/README.md) |
| L3 의 RTT 100/200 매트릭스, 느린 팔로워 RTT 0 | 같은 머신에서 Go 테스트. RTT 0 만 재실행 | [L3 이상 징후](SmartBFT_Pipeline/results/2026-12-03-third-bench/README.md) |
| F1 `cells/` 의 RTT > 0 정상 셀 | gRPC 창 인공물 | [F1 §2](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md) |
| F1 `cells/` 의 리더 크래시 TPS 열 | 같은 인공물 조건 | [F1 §3](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md) |
| `slow-follower-w4`, `-w4-2` | 피어가 느린 orderer 에서 블록 수신 | [F1 §5](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md) |
| `slow-follower-w4-3`, `-adaptive`, `-adaptive-2`, `weak-follower-cpu0.3-*` | 중복 순서화로 TPS 오염 | [F1 §5, §7](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md) |
| `fix-rejoin-rate300-w4` | 통합 테스트와 겹침 | [F2 B1](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md) |
| `fix-rtt20-w1`, `fix-rtt20-w4`, `fix-rtt100-w4` | lint, `-race` 테스트와 겹침 | [F2 B5](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md) |

무효 셀을 지우지 않고 표시해 둔 것은 좋은 관행이다. 다만 이런 사고가 네 번(L2 절전, L3·F2 B1·F2 B5 의 겹침) 났다는 것은 측정 장비가 격리되어 있지 않다는 뜻이고, 표시되지 않은 겹침이 더 없다는 보장이 없다.

---

## 통계적 타당성

1. **반복 회수.** 대부분 1회다. 가장 많은 것이 4회(B5), 그다음이 3회(A1, A3, 라이브러리 크래시). 원본 대비 정상 구간 비교는 1회다.
2. **불확실성 표기가 없다.** 평균, 표준편차, 신뢰구간, 검정이 어디에도 없다. 3회짜리는 최소~최대, 4회짜리는 중앙값만 있다.
3. **관측된 편차가 주장하려는 차이와 같은 크기다.**
   - MaxMessageCount 100, RTT 50, W=1 의 3회: 572.0~728.0. 최대/최소 = 1.27 (728.0 / 572.0) ([F2 A1](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md)).
   - 같은 조건의 정적 W=4 두 셀: 685.3, 759.7. 1.11 (759.7 / 685.3) ([F1 한계](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md)).
   - B5 의 `fix` W=4 네 번: 433.4, 604.6, 608.4, 588.7. 한 번이 나머지보다 약 26 % 낮다(433.4 / 588.7 = 0.74). 원인 불명([F2 B5](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md)).
   - 라이브러리 RTT 0: ±10 % ([L3 이상 징후](SmartBFT_Pipeline/results/2026-12-03-third-bench/README.md)).
   
   이 편차 아래에서 1회 측정으로 말할 수 있는 것은 2배 이상의 차이뿐이다. W=1 = base, adaptive batch 의 6 %, adaptive depth 의 비용, MaxMessageCount 100 의 1.26× 는 전부 판정 불가다.
4. **측정 구간이 짧다.** 라이브러리 15 s, Fabric 40 s. 0.8~1.4 s 의 멈춤 한 번이 Fabric 40 s 셀의 2~3.5 % 다(0.8 / 40 = 0.02, 1.4 / 40 = 0.035).
5. **워밍업.** 라이브러리는 30 결정. Fabric 은 없다. Caliper TPS 에 시작 구간이 들어가고, orderer blocks/s 는 가운데 80 % 만 쓴다([parse.py](SmartBFT_Pipeline/bench/fabric/parse.py)). 두 지표의 구간이 달라 같은 셀에서 8 % 어긋난다(35절).
6. **측정 순서.** B5 만 이미지를 번갈아 쟀다. 나머지는 구성별로 묶어 순서대로 돌렸다. 호스트 상태(온도, 백그라운드 작업)의 시간 변화가 구성 차이로 읽힐 수 있다. B5 에서 "첫 묶음의 `fix` 가 낮았다" 는 관찰이 그 위험을 직접 보여 준다.
7. **지연 통계.** Fabric 은 평균·최대·최소뿐이다. p50/p95/p99 가 없다. 라이브러리는 p50/p99 가 있지만 closed-loop 대기 시간이라 처리량의 함수다. 꼬리 지연에 대한 주장은 할 수 없다.
8. **이론 상한을 넘는 배율.** W=4 의 4.18× 는 잡음의 증거다(36절). 논문에 그대로 실으면 심사자가 바로 묻는다.
9. **선택 편향의 여지.** 결함을 고칠 때마다 다시 쟀고(PR #9, #13, #14~#16) 좋은 값이 나온 세대의 수치를 쓴다. 각 재측정은 정당하지만, 사전에 정한 측정 계획(셀, 회수, 채택 기준)이 없다. 반복 회수도 "편차가 큰 조건은 회수를 적었다" 수준이다.
10. **독립성.** 검토 기록 자체가 "작성자와 리뷰어가 같으므로 독립 리뷰가 아니다" 라고 적고 있다([decisions-2026-12-04.md](SmartBFT_Pipeline/docs/notes/decisions-2026-12-04.md)).

---

## 추가 실험 계획

우선순위 순이다. 각 항목에 그것이 받치는 주장을 적었다. 공통 규칙: 셀당 **최소 5회**(가능하면 10회), 구성 순서를 무작위로 섞거나 번갈아 실행, 측정 구간 120 s 이상에서 앞 30 s 를 버림, 중앙값과 95 % 신뢰구간(부트스트랩) 보고, 측정 중 호스트에 다른 작업이 없음을 기록(호스트 CPU 를 함께 기록해 겹친 셀을 자동으로 버림).

### P0. 없으면 핵심 주장이 서지 않는 것

1. **최종 코드 대 진짜 원본, 정상 구간 전체 격자.**
   - 구성: `base`, `fix` W=1, 2, 4, 8.
   - 축: RTT 0 / 10 / 50 / 100 / 200 ms × MaxMessageCount 10 / 100 / 500.
   - 부하: 포화(closed-loop)와 고정 속도 둘 다.
   - 받치는 주장: "원본 대비 처리량 향상", "W=1 은 원본과 같다", "W 에 따른 추세". 지금은 1회짜리 12셀과 원본 없는 3회짜리뿐이다.
2. **다중 호스트.**
   - orderer 마다 호스트(또는 CPU 가 전용으로 묶인 VM) 하나, 피어와 부하 생성기는 별도 호스트. 지연은 netem 또는 실제 리전 간 배치.
   - 받치는 주장: 모든 처리량 수치. 특히 MaxMessageCount 100/500 과 RTT 0/20 에서 W 의 효과가 있는지 없는지는 약 700 tx/s 상한이 걷혀야 판정된다.
3. **"잘 조정한 원본" 대조군.**
   - `base` 에서 MaxMessageCount (10~1000)와 BatchTimeout 을 훑어 RTT 별 최고 처리량과 그때의 지연을 구한다. 그 최선의 원본과 `fix` 의 최선을 비교한다. 라이브러리에서도 W=1 에 배치 100/200/400/800 을 준다.
   - 받치는 주장: "이득이 배치 설정으로는 얻을 수 없는 것이다". 결과가 반대로 나오면 주장을 "같은 처리량에서 지연이 낮다" 로 좁혀야 한다.
4. **열린 고리 처리량-지연 곡선.**
   - `base`, W=1, 4, 8 에 대해 고정 속도를 포화 직전까지 8~10 단계로 올린다. RTT 20 / 50 / 100, MaxMessageCount 10 / 100.
   - 트랜잭션별 지연을 기록해 p50 / p95 / p99 를 낸다(Caliper 요약은 평균·최대·최소뿐이므로 별도 기록 필요).
   - 받치는 주장: "같은 부하에서 지연이 준다", "포화점이 뒤로 간다". 블록 크기를 키워도 남는 유일한 이득이 지연이므로 논문의 중심 그림이 되어야 한다. 지금은 RTT 100 한 점, 1회씩 6셀이다.

### P1. 논문의 표를 채우는 것

5. **2×2 요인 실험(파이프라이닝 × adaptive batch).**
   - 네 칸 전부 같은 이미지(`fix`), 여기에 `base` 를 기준선으로 추가.
   - 부하: 낮음(50 tx/s), 중간(포화의 50 %), 포화, 그리고 **변하는 부하**(계단, 버스트). RTT 20 / 100. MaxMessageCount 상한 100 / 500.
   - 받치는 주장: 각 기법의 단독 효과와 상호작용. adaptive batch 는 지금 "뒤지지 않는다" 까지만 보였다.
6. **adaptive depth 의 존재 이유를 보이는 실험.**
   - 느린 팔로워의 지연을 0 / 20 / 50 / 100 ms 로, CPU 제한을 0.3~1.0 코어로 훑고, 팔로워가 탈락하지 않는 범위와 처리량을 켠 경우·끈 경우로 비교한다. 피어의 블록 출처를 고정한다.
   - 받치는 주장: "adaptive depth 가 뒤처진 팔로워를 보호한다". 지금은 이득을 보인 셀이 없다. 보이지 못하면 기여 목록에서 빼야 한다.
7. **노드 수 확장성.**
   - Fabric 에서 orderer 4 / 7 / 10 / 13, W=1 / 4 / 8, RTT 0 / 50 / 100. 다중 호스트가 전제다. 라이브러리에서는 N=13 과 RTT 100/200 을 추가하고 `GOMAXPROCS` 를 N 과 무관하게 고정한다.
   - 받치는 주장: "N 이 커져도 이득이 유지된다".
8. **자원 비용.**
   - 컨테이너별 CPU 시간(cgroup `cpu.stat`), RSS 최대값, 인터페이스별 송수신 바이트와 메시지 종류별 개수, WAL append 횟수·바이트·fsync 지연(PR #2 의 지표를 실제로 수집).
   - W=1 / 2 / 4 / 8 과 `base` 에 대해 tx 당 값으로 정규화한다.
   - 라이브러리 하네스에 디스크 WAL(fsync 켬) 옵션을 넣어 W × RTT 를 다시 잰다.
   - 받치는 주장: "파이프라이닝의 비용이 감당할 만하다". 지금은 근거가 0 이다.
9. **원본 바이너리의 라이브러리 처리량.**
   - `baseline` 태그 바이너리로 W × RTT 격자의 W=1 행을 5회 재고 fork W=1 과 비교한다.
   - 받치는 주장: "깊이 1 에서 원본과 성능이 같다" (라이브러리 수준).

### P2. 장애와 현실성

10. **장애 실험의 보강.**
    - 리더 크래시: `base`, 최종 코드 W=1 (재전송 없음), W=1 + 재전송, W=2 / 4 / 8. LeaderHeartbeatTimeout 을 2 / 5 / 10 s 로 바꿔 가며 10회씩. 복구 뒤 60 s 의 정상 처리량까지 기록.
    - 리더 재시작, 연속 리더 장애(f=1 한도 안), 리더 로테이션 켠 구성(깊이 > 1 과 양립하지 않는다면 그 제약을 명시).
    - 받치는 주장: "깊이가 복구를 해치지 않는다". 재전송과 깊이의 효과를 분리해 보고한다.
11. **Byzantine 행동.**
    - Byzantine 리더: 제안 보류·지연, 이중 제안(같은 순번에 다른 블록), 창 안의 일부 순번만 제안. Byzantine 팔로워: 잘못된 서명, 선택적 침묵, 뒤늦은 투표.
    - 지표: 탐지까지의 시간, 뷰 체인지 횟수, 그동안의 처리량, 복구 뒤 처리량. W=1 / 4 / 8.
    - 받치는 주장: "BFT 조건에서도 이득과 안전성이 유지된다". 파이프라이닝은 한 번의 뷰 체인지가 버리는 진행 중 제안이 W 개이므로 Byzantine 리더가 유발하는 손실이 W 에 비례할 수 있다. 이 비용을 재야 한다.
12. **네트워크 현실성.**
    - 손실 0.1 / 1 %, 지터 ±10~20 %, 대역폭 10 / 100 Mbit/s. 지연을 클라이언트·피어 구간에도 넣는다. 연결이 맺어진 뒤 지연이 바뀌는 조건(gRPC 창 문제의 재현)도 포함.
    - 받치는 주장: "WAN 배치에서의 이득". 지금의 지연-only 모델은 파이프라이닝에 가장 유리한 조건이다.
13. **워크로드 현실성.**
    - 조직 2~4개, 조직당 피어 2대, AND 보증 정책, 읽기·쓰기 혼합과 MVCC 충돌, payload 1 KB / 10 KB.
    - 받치는 주장: "종단 처리량의 이득". 피어 검증이 병목이 되는 경계를 찾아 적용 범위를 명시한다.
14. **측정 기반의 정비.**
    - 피어의 블록 출처 고정, 결정별 라운드 지연의 직접 기록, 0.8~1.4 s 공백과 B5 의 부하 쪽 멈춤의 원인 규명, "원본" 의 단일 정의(v1.0.2 또는 `baseline` 태그 중 하나), 환경 기록(호스트 OS, VM 커널, Go 빌드 버전) 완비, 사전 등록한 측정 계획.
    - 받치는 주장: 모든 수치의 재현성.

---

## 심사자 관점의 지적

1. **대표 결과가 원본에 불리한 설정에서만 성립한다.** 2.5~4.2배는 MaxMessageCount 10 의 값이다. 100 에서는 0.95×~1.26×, 500 에서는 1.02× 다([F2 A1](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md)). 블록당 10건은 운영 환경의 설정으로 보기 어렵고, 원본을 조정한 대조군이 없다. 이대로면 "약한 기준선" 이라는 지적으로 반려 사유가 된다.

2. **원본과의 직접 비교가 1회 측정이고, 최종 코드는 원본과 비교된 적이 없다.** 원본 대비 배율은 40 s 셀 하나씩이다([F1 §1](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md)). 반복이 있는 배율은 포크 W=1 이 분모다. 라이브러리 처리량 표에는 원본 바이너리가 없다. 포크 W=1 이 한동안 원본과 달랐다는 기록까지 있다([reservation-control](SmartBFT_Pipeline/results/2026-12-03-reservation-control/README.md)). 그리고 두 수준이 서로 다른 커밋을 "원본" 이라 부른다.

3. **전부 노트북 1대다.** orderer 4대, 피어, 체인코드, 부하 생성기가 10 코어를 나눠 쓴다. 약 700 tx/s 의 상한이 RTT 0, RTT 20 의 W=4, 큰 블록 셀 전부를 지배한다. 측정이 깨진 일이 네 번 기록됐다(머신 절전 1번, 다른 작업과 겹침 3번). 분산 합의 프로토콜의 성능 평가로는 환경이 부족하다.

4. **통계가 없다.** 셀당 1~4회, 15~40 s, 신뢰구간 없음, 같은 조건의 편차 최대 27 %, 원인 모를 0.8~1.4 s 멈춤, 이론 상한을 넘는 배율 4.18×. 2배 미만의 차이는 어느 것도 판정할 수 없다.

5. **부하 모델이 결과를 만든다.** 주 실험은 closed-loop 고정 백로그다. 지연은 처리량의 역수이므로 "지연 75 % 감소" 는 독립된 결과가 아니다. 백로그 400 이 W=4 의 블록 크기(41~48건)를 정했다. 열린 고리 측정은 1회짜리 6셀이고 백분위가 없다. 블록 크기를 키워도 남는 이득이 지연뿐이라면, 그 지연 측정이 논문에서 가장 약한 부분이다.

6. **장애 복구의 개선을 파이프라이닝에 귀속할 수 없다.** 복구를 가른 것은 pre-prepare 재전송이고, 깊이 1 에 재전송만 켠 빌드가 같은 시간에 복구한다([F2 A3](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md)). 원본의 30 s, 97 s 는 upstream 결함이다. 최종 코드의 W=1 은 여전히 그 결함을 갖는다. Byzantine 행동 아래의 측정은 없다. 팔로워 크래시에서 W=4 가 유리해 보였던 결과는 하네스 효과로 정정됐다.

7. **세 기여 중 둘은 이득을 보인 측정이 없다.** adaptive depth 는 이긴 셀이 없고 기본값이 꺼져 있다([F1 §5](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md)). adaptive batch 는 수정 전에 정적 배치보다 약 30 % 낮았고(487.0 / 685.3 = 0.71) 수정 뒤에는 호스트 상한에서 동률이다([F2 B2](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md)). 변하는 부하에서의 측정이 없으므로 "adaptive" 라는 이름을 받칠 자료가 없다. 논문의 기여가 사실상 파이프라이닝 하나로 줄어든다.

8. **범위가 좁고 비용이 빠져 있다.** Fabric 에서는 orderer 4대, W ≤ 4, RTT 0/20/50/100 뿐이다. 조직 1개·피어 1대·쓰기 전용·지연-only 네트워크는 합의가 병목이 되도록 고른 조건이다. CPU·메모리·네트워크·WAL 비용은 숫자가 없고, 라이브러리의 선형 배율은 인메모리 WAL 위의 값이다. 느린 팔로워가 탈락해 돌아오지 못하는 한계([F2 B4](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md))는 높은 처리량일수록 심해지는데 이것이 파이프라이닝의 비용으로 정량화되지 않았다.

덧붙임. 저자가 무효 셀을 지우지 않고 표시했고, 불리한 결과(MaxMessageCount 100, adaptive batch 의 패배, 팔로워 크래시 정정)를 README 에 스스로 적었다는 점은 인정한다. 문제는 정직성이 아니라 **증거의 양과 설계**다. 지금 자료는 "조건을 맞추면 깊이만큼 빨라진다" 는 예비 결과이고, 저널 논문의 평가 절로는 P0 네 항목이 채워져야 한다.

---

## 미확인 목록

- Fabric 측정 시점의 호스트 OS 버전, Docker Desktop VM 의 커널, orderer 바이너리를 빌드한 Go 버전.
- L1 의 OS 표기("macOS 14.6")와 L2·L3 의 표기("macOS 15.7.3") 중 어느 쪽이 맞는지.
- 약 700 tx/s 호스트 상한을 만드는 구성요소(Caliper, 피어, orderer 중 무엇인지).
- 정상 셀의 0.8~1.4 s 블록 공백과 B5 의 부하 쪽 멈춤의 원인.
- 라이브러리 크래시 구성에서 W=4 의 크래시 전 TPS 가 baseline 의 약 1.2배에 그치는 이유.
- 라이브러리 W=1 크래시의 30.5 s 기전(README 가 추정으로 표시).
- Fabric orderer 의 WAL 이 놓인 저장 경로의 fsync 특성.
- [decisions-2026-12-03.md](SmartBFT_Pipeline/docs/notes/decisions-2026-12-03.md) 는 이 검토에서 읽지 못했다.
