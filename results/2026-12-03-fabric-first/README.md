# 2026-12-03 Fabric 1차 측정: Fabric + netem + Caliper 에서 파이프라인 깊이 W

SmartBFT 포크를 Hyperledger Fabric orderer 에 넣고 처음으로 종단 처리량을 잰 실행이다(2026-12-03~04).
라이브러리 단독 벤치(`results/2026-12-03-third-bench`)가 보인 "RTT 가 있으면 TPS 가 W 에 비례" 가
Fabric 의 블록 조립, 검증, 원장 기록, gRPC 전송을 거쳐도 남는지를 본다. 곁들여 크래시, 느린 팔로워,
adaptive depth, adaptive batch 를 한두 셀씩 쟀다.

수치는 셀당 1~2회, 정상 셀 40 s, 크래시 셀 90 s 다. 경향을 보는 1차 측정이고 통계적 주장을 할 표본 수가 아니다.
판정과 선택은 [docs/notes/decisions-2026-12-03.md](../../docs/notes/decisions-2026-12-03.md) 10~20번.

> **2026-12-04 정정.** 이 문서를 리뷰한 뒤 [2차 측정](../2026-12-04-fabric-second/README.md)으로 다음을 고쳤다.
> 처리량 배율은 MaxMessageCount 10 에서만 성립한다. 팔로워 크래시의 11 s 정지는 측정 방법의 효과다.
> 재시작한 팔로워는 baseline 에서도 합류하지 못한다. adaptive depth 의 "약 7 % 비용" 은 편차 안이라 주장하지 않는다.
> 아래 본문에서 해당 문장에 "정정" 을 달았다. 표의 수치는 그대로다.

## 요약

| 질문 | 답 |
|---|---|
| Fabric 에서도 파이프라인이 처리량을 올리나 | **MaxMessageCount 10 에서** 그렇다. RTT 20 / 50 / 100 ms 에서 W=4 가 baseline 의 2.54× / 3.77× / 4.18×, W=2 가 1.87× / 2.05× / 2.12×. 전 셀 실패 0, 뷰 체인지 0. 블록을 100건으로 키우면 W=1 이 같은 처리량을 낸다(RTT 20 에서 624.9 TPS, 8절). 2차 측정 A1 |
| W=1 은 baseline 과 같은가 | 같다. 모든 RTT 에서 TPS 차이 5 % 이내(240.9 대 242.4, 111.4 대 108.9, 58.0 대 55.9) |
| RTT 0 에서는 | W 와 무관하게 576~587 TPS. 단일 호스트의 CPU 상한(약 60~64 blocks/s)에 막힌다. RTT 20 의 W=4 도 이 상한에 닿았다 |
| 1차 실행의 RTT>0 수치는 왜 버렸나 | 지연을 gRPC 연결이 맺어진 뒤에 넣어 흐름 제어 창이 64 KB 에 묶였다. 측정 방법의 인공물이고 프로토콜과 무관하다. 2차에서 지연을 연결 전에 넣어 다시 쟀다 |
| 리더 크래시 | baseline 은 31.8 s, 117.8 s 멈췄다(둘째는 실패 439건). 재전송만 켠 W=1 은 10.6 s, W=4 는 9.4~9.6 s |
| 팔로워 크래시 | W=1 빌드는 4회 모두 약 11.4 s 멈추고 W=4 는 3회 모두 0.3 s 이하. 정정: 죽은 주소가 응답하지 않아 생기는 측정 방법의 효과다. 주소가 응답하면 양쪽 다 멈추지 않고, 고정 속도에서는 W=4 도 멈춘다(2차 A4) |
| 재시작한 팔로워는 합류하나 | 전부하의 W=4 에서는 3회 모두 합의로 합류하지 못하고 sync 로만 따라왔다. baseline 도 3회 중 1회 그랬다. 정정: baseline 도 부하가 이어지면 합류하지 못한다. 합류한 2회는 재시작이 정지 구간 안에 끝난 경우다. upstream 의 한계이고 포크에서 고쳤다(2차 A4, B1) |
| adaptive depth 는 도움이 되나 | 이득을 보인 셀이 없다. 따라오지 못하는 팔로워의 탈락을 늦출 뿐이고, 따라올 수 있는 팔로워에서는 574.0 대 533.8 TPS 였다. 정정: 1회씩이고 이 호스트의 반복 편차(10 % 이상) 안이라 비용을 판정할 수 없다 |
| adaptive batch 는 도움이 되나 | W=1 에서는 조금 앞선다(661.9 대 624.9). W=4 포화 부하에서는 정적 배치에 뒤진다(487~531 대 685~760). 표본 대응 결함(PR #13)을 고친 뒤에도 같다. 원인은 지연 가드 G2 의 제어 법칙. 가드를 끈 대조 셀로 확인하고 고쳤다(2차 A5, B2) |
| 새로 드러난 것 | 뒤처진 orderer 가 전달한 요청이 리더에서 다시 순서화된다(블록의 tx 가 22~41 % 초과). upstream 의 처리 완료 ID 창(1000개) 한계가 높은 처리량에서 드러난 것. 피어 로그의 중복 tx ID 줄 수로 확인하고 고쳤다(2차 A5, B3) |

## 환경

- 호스트: Apple M1 Pro 10 코어, Docker Desktop 29.2.0 (CPU 10, 메모리 8.2 GB). 모든 컨테이너가 한 호스트에 있다.
- 네트워크: BFT orderer 4대(172.30.0.11~14), 피어 1대, CCaaS kv 체인코드, 채널 `bench`.
- 지연: orderer 사이에만 netem 으로 방향마다 RTT/2. 클라이언트, 피어 쪽에는 지연이 없다.
- 채널 설정: BatchTimeout 1 s, MaxMessageCount 10(`batch100-*` 셀은 100), AbsoluteMaxBytes 10 MB, PreferredMaxBytes 2 MB.
- SmartBFT 옵션: RequestBatchMaxInterval 50 ms, RequestForwardTimeout 2 s, RequestComplainTimeout 20 s,
  ViewChangeTimeout 20 s, ViewChangeResendInterval 5 s, LeaderHeartbeatTimeout 10 s, LeaderHeartbeatCount 10,
  CollectTimeout 1 s, RequestPoolSize 2000.
- 부하: Caliper 0.6.0, `put.js`(트랜잭션마다 새 키, 값 64 B). 워커 4, fixed-load 백로그 400(닫힌 고리).
  `rate50` 셀만 fixed-rate 50 tx/s.
- 크래시 셀: 부하 시작 30 s 뒤 `docker kill`. 팔로워(orderer4)는 10 s 뒤 다시 띄운다. 리더(orderer1)는 다시 띄우지 않는다.
- MaxMessageCount 10 일 때 pre-prepare 한 개가 약 31 KB 다.

| 이미지 태그 | Fabric | SmartBFT | 용도 |
|---|---|---|---|
| `base` | upstream main `98dc3b24ff` | upstream v1.0.2 | 비교군 |
| `pipe` (1차) | 포크 `686bc74d81` | 포크 `f6903d8c` | `cells/` |
| `pipe` (2차) | 포크 `69dccf947a` | 포크 `3985d775` (PR #12 포함) | `cells-2/` 의 steady, follower, slow, weak, batch100(수정 전) |
| `pipe` (재측정) | 포크 `710084e762` | 포크 `e9bb140a` (PR #13 포함) | `cells-2/` 의 `*-fix`, `*-fix-2`, `batch100-load400-w4-2`, `slow-follower-w4-3` |
| `exp` | 포크 `exp/w1-resend` `e5e6e72a04` | 포크 | 깊이 1 에 pre-prepare 재전송만 켠 빌드. 측정 전용 |
| `diag` | `710084e762` + 튜너 로그를 Info 로 올린 일회용 변경 | `e9bb140a` | `diag/`. 변경은 커밋하지 않았다 |

`base` 는 W=1 만 가능하다. `pipe` 는 채널 설정이 아니라 orderer 로컬 옵션으로 깊이를 받는다
([docs/pr/feat-fabric-pipeline.md](../../docs/pr/feat-fabric-pipeline.md)).

## 실행

```sh
cd bench/fabric
./setup.sh                                   # 바이너리, 이미지, 인증서, genesis, 체인코드
OUT_DIR=<dir> ./matrix.sh                    # 1차: steady, leader-crash, follower-crash (NETEM_WHEN=late)
OUT_DIR=<dir> ./matrix2.sh steady follower depth batch extra batch2    # 2차와 추가 셀
./cell.sh <이름> <base|pipe|exp> <깊이> <RTT ms> [normal|follower-crash|leader-crash] [초]
python3 report.py <cells 디렉터리>            # 아래 표
```

셀 하나는 네트워크를 새로 띄우고 지우는 독립 실행이다. `cell.sh` 의 환경 변수: `LOAD`, `RATE`, `WORKERS`,
`ADAPTIVE_BATCH`, `ADAPTIVE_DEPTH`, `GENESIS`, `NETEM_WHEN`, `NETEM_SIDE`, `SLOW4_MS`, `CPUS4`.

## 1. 정상 구간 (2차, 지연을 연결 전에 넣음)

| RTT ms | 빌드 | W | Caliper TPS | 평균 지연 s | 최대 지연 s | 실패 | orderer2 blocks/s | 중앙 블록 간격 ms | 뷰 체인지 | 피어의 블록 출처 |
|---|---|---|---|---|---|---|---|---|---|---|
| 20 | base | 1 | 242.4 | 1.19 | 1.70 | 0 | 24.95 | 39 | 0 | orderer3 |
| 20 | pipe | 1 | 240.9 | 1.20 | 1.68 | 0 | 24.74 | 39 | 0 | orderer1 |
| 20 | pipe | 2 | 452.6 | 0.54 | 0.95 | 0 | 47.07 | 22 | 0 | orderer3 |
| 20 | pipe | 4 | 615.6 | 0.36 | 0.90 | 0 | 64.17 | 10 | 0 | orderer2 |
| 50 | base | 1 | 108.9 | 2.53 | 3.77 | 0 | 11.14 | 86 | 0 | orderer1 |
| 50 | pipe | 1 | 111.4 | 2.36 | 3.61 | 0 | 11.47 | 86 | 0 | orderer2 |
| 50 | pipe | 2 | 223.0 | 1.28 | 1.90 | 0 | 23.06 | 46 | 0 | orderer2 |
| 50 | pipe | 4 | 410.6 | 0.61 | 1.11 | 0 | 42.74 | 18 | 0 | orderer2 |
| 100 | base | 1 | 55.9 | 4.81 | 6.95 | 0 | 5.95 | 168 | 0 | orderer4 |
| 100 | pipe | 1 | 58.0 | 4.61 | 6.86 | 0 | 5.96 | 167 | 0 | orderer4 |
| 100 | pipe | 2 | 118.3 | 2.36 | 3.50 | 0 | 12.21 | 99 | 0 | orderer2 |
| 100 | pipe | 4 | 233.7 | 1.20 | 1.74 | 0 | 24.15 | 26 | 0 | orderer2 |

| RTT ms | base TPS | W=1 | W=2 | W=4 | W=2 배율 | W=4 배율 |
|---|---|---|---|---|---|---|
| 20 | 242.4 | 240.9 | 452.6 | 615.6 | 1.87× | 2.54× |
| 50 | 108.9 | 111.4 | 223.0 | 410.6 | 2.05× | 3.77× |
| 100 | 55.9 | 58.0 | 118.3 | 233.7 | 2.12× | 4.18× |

- W=1 은 baseline 과 같다. 블록 간격의 중앙값이 RTT 20 / 50 / 100 에서 39 / 86 / 167 ms 로, 라운드 하나가 왕복 약 1.7~2회다.
- W=4 의 배율은 RTT 가 클수록 4 에 가깝다. RTT 20 의 615.6 TPS 는 64.17 blocks/s 로 호스트 상한이다(RTT 0 의 61~62 blocks/s 와 같은 수준). 즉 RTT 20 의 2.54× 는 프로토콜이 아니라 호스트가 정한 값이다.
- RTT 100 의 4.18× 는 1회 측정이다. W=1 기준으로는 4.03× 다. 3회씩 다시 잰 2차 A1 에서는 3.98× (57.4 대 228.6) 다.
- 평균 지연은 W 에 반비례에 가깝게 준다(RTT 100: 4.81 → 2.36 → 1.20 s). 닫힌 고리 백로그 400 이므로 지연은 처리량의 역수다.

RTT 0 은 1차에서만 쟀다(지연이 없으므로 아래 인공물과 무관).

| RTT ms | base | W=1 | W=2 | W=4 |
|---|---|---|---|---|
| 0 | 584.8 | 587.2 | 577.1 | 576.2 |

## 2. 1차 실행과 gRPC 창 인공물

1차(`cells/`)는 채널을 만들고 orderer 들이 서로 연결한 **뒤에** netem 을 걸었다.

| RTT ms | base TPS | W=1 | W=2 | W=4 | W=2 배율 | W=4 배율 |
|---|---|---|---|---|---|---|
| 0 | 584.8 | 587.2 | 577.1 | 576.2 | 0.99× | 0.99× |
| 20 | 238.2 | 241.6 | 415.5 | 450.8 | 1.74× | 1.89× |
| 50 | 109.0 | 110.5 | 202.3 | 296.9 | 1.86× | 2.72× |
| 100 | 52.5 | 55.4 | 92.6 | 152.3 | 1.76× | 2.90× |

W=4 가 RTT 50 에서 30.3 blocks/s, RTT 100 에서 15.8 blocks/s 로 막혔다. 둘 다 "왕복 한 번에 약 48 KB"
(30.3 × 31 KB × 0.05 s, 15.8 × 31 KB × 0.1 s)와 맞는다.

원인을 좁힌 과정:

1. 첫 가설은 TCP small queue 와 netem 을 보내는 쪽에 건 배치의 상호작용이었다. **틀렸다.** 받는 쪽에 걸어도 같았다
   (`verify/verify-rtt100-w4-recv`: 15.71 blocks/s, 151.8 TPS).
2. 같은 netem 을 지나는 맨 TCP 탐침(`bench/cmd/tcpprobe`, 방향마다 50 ms)은 정상이었다. 31 KB 메시지를 43 ms 간격으로
   보내면 중앙값 53 ms, p90 56 ms. 31 KB 넷을 한꺼번에 보내도 중앙값 58 ms, p90 61 ms. 커널과 netem 은 병목이 아니다.
3. 남은 것은 gRPC 다. gRPC-go 의 BDP 추정기는 측정한 대역폭이 그때까지의 최댓값일 때만 HTTP/2 흐름 제어 창을 키운다.
   지연 없이 시작한 연결은 초기에 매우 높은 대역폭을 기록하므로, 뒤에 지연이 생기면 창이 초기값 64 KB 에서 자라지 않는다.
4. 확인: 지연을 연결 전에 걸면 사라진다(`verify/verify-rtt100-w4-early`: 24.83 blocks/s, 240.4 TPS).

| 셀 (RTT 100, W=4) | netem 시점 | 위치 | blocks/s | TPS |
|---|---|---|---|---|
| steady-rtt100-w4 (1차) | 연결 뒤 | 보내는 쪽 | 15.78 | 152.3 |
| verify-rtt100-w4-recv | 연결 뒤 | 받는 쪽 | 15.71 | 151.8 |
| verify-rtt100-w4-early | 연결 전 | 보내는 쪽 | 24.83 | 240.4 |
| steady-rtt100-w4 (2차) | 연결 전 | 보내는 쪽 | 24.15 | 233.7 |

그래서 1차의 RTT>0 정상 셀은 무효로 하고 2차로 대체했다. W=1 은 왕복당 31 KB 라 창에 닿지 않아 1차와 2차가 같다.
실제 WAN 배포는 연결이 처음부터 지연 위에서 맺어지므로 2차 조건이 맞다. 다만 운영 중 경로 지연이 크게 늘면 같은 현상이
생길 수 있다는 점은 Fabric 운영 쪽의 참고 사항이다.

## 3. 리더 크래시 (1차, RTT 20, 90 s)

| 셀 | 빌드 | W | Caliper TPS | 실패 | 최대 지연 s | 최장 블록 공백 s | 뷰 체인지 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| leader-crash-base-1 | base | 1 | 132.4 | 0 | 33.05 | 31.79 | 2 |
| leader-crash-base-2 | base | 1 | 46.4 | 439 | 58.48 | 117.85 | 6 |
| leader-crash-w1-resend-1 | exp | 1 | 213.2 | 0 | 12.13 | 10.58 | 1 |
| leader-crash-w1-resend-2 | exp | 1 | 209.9 | 0 | 12.21 | 10.56 | 1 |
| leader-crash-w4-1 | pipe | 4 | 453.3 | 0 | 10.04 | 9.56 | 1 |
| leader-crash-w4-2 | pipe | 4 | 489.6 | 0 | 10.07 | 9.44 | 1 |

- baseline 은 뷰 체인지를 2회, 6회 거쳤고 둘째 실행은 117.85 s 동안 블록이 없어 요청 439건이 실패했다.
  라이브러리 단독 벤치의 발견 B(뷰 시작 경쟁)와 같은 모양이다. upstream 보고:
  [hyperledger/SmartBFT#810 코멘트](https://github.com/hyperledger/SmartBFT/issues/810#issuecomment-7377295677),
  재현 기록 `results/2026-12-03-view-start-race`.
- `exp`(깊이 1, pre-prepare 재전송만 켬)와 W=4 는 뷰 체인지 1회, 공백 약 10 s 다. LeaderHeartbeatTimeout(10 s)과 같은 크기다.
  깊이 1 인 `exp` 가 W=4 와 같으므로, 복구 시간을 줄인 것은 깊이가 아니라 재전송이다.
- 이 셀들은 2차에서 다시 재지 않았다. 공백 길이는 타이머가 정하므로 창 인공물의 영향이 작다고 보지만,
  **TPS 열은 1차 조건(창 인공물) 아래의 값**이다.

## 4. 팔로워 크래시와 재합류 (RTT 20, 90 s)

1차:

| 셀 | 빌드 | W | Caliper TPS | 실패 | 최대 지연 s | 최장 블록 공백 s | 뷰 체인지 | orderer4 sync 회수 | orderer4 마지막 합의 블록 / 나머지 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| follower-crash-base | base | 1 | 207.2 | 0 | 12.91 | 11.34 | 0 | 6 | 1879 / 1879 |
| follower-crash-w1-resend | exp | 1 | 206.6 | 0 | 12.96 | 11.36 | 0 | 11 | 1876 / 1876 |
| follower-crash-w4 | pipe | 4 | 534.6 | 0 | 1.44 | 0.25 | 0 | 61 | 1574 / 4806 |

2차:

| 셀 | 빌드 | W | Caliper TPS | 실패 | 최대 지연 s | 최장 블록 공백 s | 뷰 체인지 | orderer4 sync 회수 | orderer4 마지막 합의 블록 / 나머지 | 피어의 블록 출처 |
|---|---|---|---|---|---|---|---|---|---|---|
| follower-crash-base-1 | base | 1 | 211.4 | 0 | 12.91 | 11.43 | 0 | 9 | 1924 / 1924 | orderer1 |
| follower-crash-base-2 | base | 1 | 205.0 | 0 | 12.87 | 11.35 | 0 | 139 | 657 / 1858 | orderer3 |
| follower-crash-w4-1 | pipe | 4 | 574.6 | 0 | 0.97 | 0.26 | 0 | 75 | 1483 / 5168 | orderer1 |
| follower-crash-w4-2 | pipe | 4 | 590.6 | 0 | 1.27 | 0.27 | 0 | 62 | 1651 / 5298 | orderer4 |

**공백.** W=1 빌드(base 3회, exp 1회)는 orderer4 를 죽인 순간부터 약 11.4 s 동안 블록이 없다. W=4 는 3회 모두 0.3 s 이하다.
리더 로그가 다르다. W=1 은 `Failed sending to 4: connection ... is in state CONNECTING` 이 6~7줄뿐이고,
W=4 는 즉시 실패하는 `Unavailable` 이 2,288~2,865줄이다. 차이는 Fabric cluster comm 과 gRPC 연결 상태에서 오는 것으로
보이지만 **기전을 확정하지 못했다.** f=1 에서 팔로워 하나가 죽어도 합의는 진행되어야 하므로 W=1 의 11 s 공백 자체가
설명이 필요한 현상이다. 이 차이를 파이프라인의 성질로 주장하지 않는다.

**재합류.** 표의 "마지막 합의 블록 / 나머지" 는 orderer4 가 sync 가 아니라 합의로 마지막에 커밋한 블록 번호와
다른 orderer 의 높이다. 같으면 합의에 다시 합류한 것이다.

- W=4: 3회 모두 합류하지 못했다(1574/4806, 1483/5168, 1651/5298. sync 61~75회로 높이만 따라옴).
- baseline: 3회 중 2회 합류(1879/1879, 1924/1924), 1회 실패(657/1858, sync 139회).
- exp: 합류(1876/1876).

추정: W=4 는 초당 55~60블록이 나가므로 재시작한 노드가 sync 를 마친 시점에 이미 창 밖이다. 확인하지 않았고,
부하가 줄면 합류하는지도 재지 않았다. 열린 문제다.

**정정(2차 A4).** 공백은 `docker kill` 이 컨테이너 주소를 없애 연결 시도가 응답 없이 기다리기 때문이다. 주소가 응답하게 하면
baseline 1.10 s, W=4 0.83 s 로 정지가 없고, 주소가 사라지는 조건에서는 W=4 도 100, 300 tx/s 에서 12.4 s, 11.3 s 멈춘다.
재합류는 baseline 도 실패한다(100 tx/s 에서 327 / 1005, 주소가 응답하는 전부하에서 636 / 2132). 위 표에서 baseline 이 합류한 2회는
재시작(10 s 뒤)이 11 s 정지 안에 끝나 따라잡을 블록이 없던 경우다. 부하를 줄여도(W=4, 100 tx/s) 합류하지 못한다.
원인은 sync 하는 동안 도착한 메시지를 버리는 것이고 2차 B1 에서 고쳤다.

## 5. 느린 팔로워, 약한 팔로워, adaptive depth (RTT 20)

- 느린 팔로워: orderer4 만 방향마다 100 ms 더 멀다(`SLOW4_MS=100`).
- 약한 팔로워: orderer4 의 CPU 를 0.3 또는 0.6 코어로 제한(`CPUS4`).

| 셀 | 빌드 | W | adaptive depth | Caliper TPS | 평균 지연 s | 실패 | orderer2 blocks/s | 깊이 변경 수(리더) | 블록의 tx − Caliper 성공 | orderer4 sync 회수 | orderer4 마지막 합의 블록 / 나머지 | 피어의 블록 출처 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| slow-follower-base | base | 1 | off | 230.5 | 1.21 | 0 | 23.84 | 0 | -3 (-0.0%) | 7 | 4 / 931 | orderer1 |
| slow-follower-w4 | pipe | 4 | off | 56.6 | 4.07 | 0 | 7.92 | 0 | -5 (-0.1%) | 11 | 10 / 342 | orderer4 |
| slow-follower-w4-2 | pipe | 4 | off | 53.0 | 4.05 | 0 | 7.31 | 0 | 1 (+0.0%) | 11 | 7 / 331 | orderer4 |
| slow-follower-w4-3 | pipe | 4 | off | 459.6 | 0.52 | 0 | 65.01 | 0 | 7232 (+39.9%) | 6 | None / 2547 | orderer2 |
| slow-follower-w4-adaptive | pipe | 4 | on | 420.1 | 0.57 | 0 | 59.88 | 5 | 6722 (+40.5%) | 6 | None / 2356 | orderer1 |
| slow-follower-w4-adaptive-2 | pipe | 4 | on | 423.1 | 0.58 | 0 | 58.84 | 5 | 5892 (+35.4%) | 6 | None / 2270 | orderer3 |
| weak-follower-cpu0.3-w4 | pipe | 4 | off | 462.8 | 0.54 | 0 | 64.64 | 0 | 7403 (+40.4%) | 6 | 34 / 2593 | orderer2 |
| weak-follower-cpu0.3-w4-adaptive | pipe | 4 | on | 479.1 | 0.49 | 0 | 56.36 | 33 | 4187 (+22.0%) | 5 | 183 / 2350 | orderer2 |
| weak-follower-cpu0.6-w4 | pipe | 4 | off | 574.0 | 0.40 | 0 | 58.99 | 0 | 40 (+0.2%) | 0 | 2279 / 2279 | orderer4 |
| weak-follower-cpu0.6-w4-adaptive | pipe | 4 | on | 533.8 | 0.44 | 0 | 55.51 | 18 | 14 (+0.1%) | 0 | 2126 / 2126 | orderer3 |

읽는 법과 결론:

- **느린 팔로워는 어느 빌드에서도 따라오지 못한다.** baseline 에서도 orderer4 는 블록 4 까지만 합의로 받고 sync 로 따라왔다(4/931).
  나머지 셋이 정족수를 이루므로 처리량은 영향이 없다(230.5 TPS).
- `slow-follower-w4`, `-w4-2` 의 56.6, 53.0 TPS 는 프로토콜 수치가 아니다. 피어가 블록을 orderer4 에서 받았다(6절).
  피어 출처가 orderer2 였던 `-w4-3` 은 459.6 TPS, 65.01 blocks/s 다.
- adaptive depth 를 켜면 깊이가 4 → 2 → 1 → 2 → 3 → 4 로 0.7 s 안에 5번 바뀌고 끝난다. orderer4 가 3W 넘게 뒤처지면
  지연 계산에서 빠지기 때문이다. 결과는 420.1, 423.1 TPS 로 끈 셀(459.6)보다 낮다.
- cpu 0.3: 끈 셀은 34 블록에서, 켠 셀은 183 블록에서 탈락한다. **탈락을 늦출 뿐 막지 못한다.**
  이 두 셀과 느린 팔로워의 W=4 셀은 TPS 가 중복 순서화(7절)로 오염되어 있어 서로 비교하지 않는다.
- cpu 0.6: orderer4 가 끝까지 따라온다. 끈 셀 574.0, 켠 셀 533.8 TPS(깊이 변경 18회). 정정: 1회씩이고 반복 편차 안이라 비용이 있다고도 없다고도 할 수 없다.
- 이득을 보인 셀이 없다. `AdaptiveDepth` 기본값은 false 로 둔다([docs/pr/feat-adaptive-depth.md](../../docs/pr/feat-adaptive-depth.md)).

## 6. 피어의 블록 출처

피어는 orderer 하나를 임의로 골라 블록을 받는다(표의 "피어의 블록 출처", `summary.json` 의 `peer_source`).
그 orderer 가 sync 로만 따라오는 중이면 피어는 블록을 묶음으로 늦게 받고, 닫힌 고리의 Caliper 는 커밋 이벤트를 기다리느라
새 요청을 내지 못한다. `slow-follower-w4`(출처 orderer4)는 orderer 쪽 합의가 멀쩡한데 종단 TPS 가 56.6 이다.

출처를 고정하지 않고 기록만 했다. 실제 배포의 성질이기 때문이다. 출처가 sync 중인 orderer 인 셀은 종단 TPS 를 비교에 쓰지 않는다.
1차는 출처를 기록하지 않았다(표의 "—").

## 7. 요청 중복 순서화

표의 "블록의 tx − Caliper 성공" 은 orderer2 가 커밋한 트랜잭션 수에서 Caliper 가 성공으로 센 수를 뺀 것이다.
대부분의 셀은 ±0.3 % 안인데, orderer4 가 뒤처진 채 처리량이 높은 셀은 +22~41 % 다(4,187~7,403건).

경로:

1. 클라이언트 요청은 모든 orderer 의 풀에 들어간다. 뒤처진 orderer4 는 자기 풀의 요청이 커밋되는 것을 제때 보지 못한다.
2. RequestForwardTimeout(2 s)이 지나면 orderer4 가 그 요청을 리더에게 전달한다.
3. 리더의 풀은 처리한 요청 ID 를 최근 1000개만 기억한다(`defaultSizeOfDelElements = 1000`, 정리 주기 5 s).
   초당 590~650 tx 면 2 s 전의 ID 는 이미 잊혔다. 전달된 사본이 새 요청으로 받아들여져 다시 순서화된다.
4. Fabric 피어는 중복 tx ID 를 무효로 표시하므로 원장 상태는 영향이 없다. 저장된 피어 로그의 `Duplicate transaction found` 줄 수가 초과분과 일치한다(slow-follower-w4-3: 7,179줄 대 7,232, weak-follower-cpu0.3-w4: 7,408줄 대 7,403, 정상 셀과 slow-follower-base: 0줄). 블록 공간과 합의 처리량이 낭비된다.

baseline 의 같은 조건(`slow-follower-base`, 230 tx/s)은 2 s 동안 460건이라 창 안에 있어 영향이 없다(−3).
upstream 코드의 한계이고 포크가 처리량을 올려 드러났다. 고치지 않고 기록했다(decisions 16번). 정정: 2차 B3 에서 고쳤다.
이 수치는 "W=4 의 TPS 가 과대 계상되는가" 와는 무관하다. 본문 TPS 는 Caliper 가 센 성공 건수다.

## 8. adaptive batch (MaxMessageCount 100, RTT 20)

| 셀 | W | adaptive batch | 부하 | Caliper TPS | 평균 지연 s | 최대 지연 s | 실패 | orderer2 blocks/s | tx/block | 피어의 블록 출처 |
|---|---|---|---|---|---|---|---|---|---|---|
| batch100-load400-w1 | 1 | off | 백로그 400 | 624.9 | 0.34 | 0.93 | 0 | 8.23 | 77.9 | orderer4 |
| batch100-load400-w1-adaptive | 1 | on | 백로그 400 | 661.9 | 0.33 | 0.81 | 0 | 10.56 | 64.7 | orderer3 |
| batch100-load400-w4 | 4 | off | 백로그 400 | 685.3 | 0.32 | 1.02 | 0 | 15.32 | 46.6 | orderer2 |
| batch100-load400-w4-2 | 4 | off | 백로그 400 | 759.7 | 0.28 | 1.90 | 0 | 15.77 | 49.4 | orderer1 |
| batch100-load400-w4-adaptive | 4 | on | 백로그 400 | 480.9 | 0.51 | 1.37 | 0 | 55.81 | 8.7 | orderer1 |
| batch100-load400-w4-adaptive-fix | 4 | on | 백로그 400 | 531.3 | 0.48 | 1.50 | 0 | 55.09 | 9.5 | orderer2 |
| batch100-load400-w4-adaptive-fix-2 | 4 | on | 백로그 400 | 487.0 | 0.50 | 1.49 | 0 | 54.91 | 9.0 | orderer4 |
| batch100-rate50-w4 | 4 | off | 고정 속도 50 tx/s | 50.0 | 0.09 | 0.18 | 0 | 12.83 | 3.9 | orderer2 |
| batch100-rate50-w4-adaptive | 4 | on | 고정 속도 50 tx/s | 50.0 | 0.06 | 0.17 | 0 | 13.72 | 3.6 | orderer1 |
| batch100-rate50-w4-adaptive-fix | 4 | on | 고정 속도 50 tx/s | 50.0 | 0.06 | 0.13 | 0 | 13.65 | 3.7 | orderer3 |

- 정적 배치에서 W=4 는 W=1 보다 블록을 작게 자주 낸다(46.6~49.4 tx/block, 15.3~15.8 blocks/s 대 77.9 tx/block, 8.2 blocks/s).
  TPS 는 685.3, 759.7 대 624.9.
- W=1 에서 adaptive 는 조금 앞선다(661.9 대 624.9).
- W=4 백로그 부하에서 adaptive 는 블록당 9 tx 안팎으로 쪼그라들어 정적 배치에 뒤진다. 블록은 초당 55개로 호스트 상한 근처다.
- 고정 속도 50 tx/s 에서는 차이가 없다(전부 50.0 TPS, 평균 지연 0.06~0.09 s).

**수정과 재측정.** 튜너가 깊이 2 이상에서 결정을 엉뚱한 제안의 표본과 짝짓는 결함을 찾아 고쳤다
([PR #13](https://github.com/s-xoxo/SmartBFT/pull/13), `e9bb140a`). `*-fix` 셀이 그 뒤의 값이다.
**결과는 달라지지 않았다**(531.3, 487.0 대 수정 전 480.9).

**진단 셀**(`diag/batch100-load400-w4-adaptive-diag`, 489.5 TPS, 9.87 tx/block). 리더의 튜너 변경 272건 전체가
[diag/tuner-orderer1.txt](diag/tuner-orderer1.txt) 에 있다. FULL(성장) 131건, GUARD_DOWN(지연 가드 G2) 125건, DRAIN 3건.

- 처음 약 8 s 동안 C 가 25 → 99 로 자란다. 그동안 라운드 지연(`lFast`)은 0.13~0.19 s, 기준(`lRef`)은 부하 전의 0.039 s.
- 결정 100개가 쌓여 G2 가 켜지는 10.5 s 시점부터 3 s 사이에 99 → 2~9 로 내려간다.
- 이후 C 는 한 자릿수 근처에서 진동한다(시간 가중 중앙값 9). C 가 작으면 지연이 기준 근처(0.04~0.06 s)로 내려와 FULL 이
  올리고, 오르면 지연이 0.08~0.26 s 로 뛰어 G2 가 내린다. G2 가 걸릴 때 `lFast/lRef` 중앙값은 2.7.
- G2 가 걸린 순간의 74 % 에서 풀에 100건 넘게(중앙값 208) 기다리고 있었다.

원인은 **G2 의 제어 법칙**이다. "지연이 최근 최솟값의 2배를 넘으면 배치를 줄인다" 는 규칙은, 큰 배치의 라운드 지연이
작은 배치의 2~5배가 되는 것이 정상인 환경(단일 호스트 CPU 병목, 깊이 4, 닫힌 고리 백로그)에서 처리량이 높은 운전점을
과부하로 판정한다. 시간 상자(수정 1회, 재측정 1회)에 따라 두 번째 수정은 하지 않았다. 후속 후보와 자세한 경과는
[docs/pr/fix-adaptive-batch-pipeline.md](../../docs/pr/fix-adaptive-batch-pipeline.md).
현재 결론: 깊이 2 이상에서 포화 부하이면 `AdaptiveBatch` 를 켜지 않는다.

## 한계

- 셀당 1~2회, 40 s. 편차를 재지 않았다. 같은 조건의 정적 W=4 두 셀이 685.3 과 759.7 로 약 10 % 벌어진다.
- 단일 호스트. orderer 4대, 피어, 체인코드, Caliper 가 10 코어를 나눠 쓴다. 약 60~64 blocks/s 가 상한이라
  RTT 0 전체와 RTT 20 의 W=4 는 호스트가 정한 값이다. 다중 호스트에서 다시 재야 한다.
- 지연은 orderer 사이에만 있다. 손실, 지터, 대역폭 제한은 넣지 않았다.
- 조직 1개, 피어 1대, 체인코드 1개, 쓰기 전용 워크로드.
- 리더 크래시 셀은 1차 조건(지연을 연결 뒤에 넣음)에서만 쟀다. 유효한 조건의 3회 측정은 2차 A3.
- 정상 구간의 배율은 MaxMessageCount 10 의 값이다. 블록 크기와의 교차는 2차 A1.
- 1차는 피어 출처와 블록 간격을 기록하지 않았다.
- W=8 이상은 재지 않았다.

## 파일

| 경로 | 내용 |
|---|---|
| `cells/` | 1차 25 셀 |
| `cells-2/` | 2차와 추가 셀 36개 |
| `verify/` | 창 인공물 확인 2 셀 |
| `diag/` | 튜너 진단 셀과 `tuner-orderer1.txt` |
| 각 셀의 `summary.json` | Caliper 결과와 orderer 별 집계(`bench/fabric/parse.py`) |
| 각 셀의 `cell.json`, `benchmark.yaml` | 셀 조건, Caliper 설정 |
| 각 셀의 `load-start`, `load-end`, `crash-time`, `restart-time` | 시각 표식 |

orderer, 피어, Caliper 의 원본 로그(`*.log.gz`, `*.log`)와 `report.html` 은 용량 때문에 저장소에 넣지 않았다. 로컬에만 있다.
