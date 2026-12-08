# Phase 1. SmartBFT 저수준 CPU 최적화

**상태: 구현 계획 (승인 대기). 코드는 아직 고치지 않았다.** 승인 뒤 이 문서에 구현, 테스트, 측정 결과를 이어 쓴다.

- 기준 코드: SmartBFT `e40982c6` (s-xoxo/SmartBFT main), Fabric `bec08b207e` (s-xoxo/fabric `feat/smartbft-pipeline`)
- 근거 자료: [2026-12-07 병목 계측 보고서](2026-12-07-bottleneck-trace.md), 그때 받은 CPU 프로파일 4개
  (`results/2026-12-07-fabric-trace/cells/n{8,16}-w4-prof/cpu-orderer{1,2}.pprof`, orderer1 이 리더)
- 표기: **[측정]** 계측·프로파일에서 나온 값, **[코드]** 소스에서 확인한 사실, **[추론]** 둘에서 끌어낸 것,
  **[추측]** 근거가 약한 것

## 1. 요약

- A1~A4 가 없애려는 CPU 를 프로파일에서 모두 더하면 orderer CPU 의 **약 5~9 %** 다 [측정 상한]. Phase 1 로 기대할 수 있는
  최대치가 이 정도다.
- 4·8노드는 CPU 가 아니라 RTT 대기가 처리량을 정하므로 TPS 는 거의 그대로일 것이다 [추론]. 16노드는 이 시험 장비에서
  CPU 에 묶여 있어 TPS 가 오를 수 있지만, 같은 조건을 반복했을 때의 편차(8노드 W=4 24.6~37.5, 16노드 W=4 12.3~17.1
  blocks/s [측정])보다 작을 가능성이 높다. **TPS 로는 차이가 구분되지 않을 수 있다.** 그래서 블록당 CPU, 서명 검증 횟수,
  직렬화 횟수, 할당량처럼 편차가 작은 지표를 판정 기준으로 삼는다(7절).
- A2 의 "중복 검증 방지"와 "정족수 이후 검증 중단"은 일부가 이미 구현돼 있다(2.2절). 남아 있는 낭비는 정족수가 차기
  전에 도착한 commit 을 전부 검증하는 것 하나다.
- 정족수, 메시지 형식과 의미, WAL 에 쓰는 내용과 순서, View Change, prefix 규칙, 순서대로 전달하는 규칙은 어느 항목도
  건드리지 않는다. 설정값(Pipeline Depth, BatchTimeout, MaxMessageCount)도 바꾸지 않는다.

| | 대상 | 프로파일에서 차지하는 CPU [측정] | 그중 없앨 수 있는 양 |
|---|---|---|---|
| A1 | SmartBFT `view.go`, `controller.go`; Fabric `cluster/stream.go` | `MsgToString` 2.2~3.9 %, 전송 로그 문자열 0~1.2 % | 거의 전부 |
| A2 | SmartBFT `view.go` | `verifyVote` 6.3~13.4 % | 그 16~20 % = 1.0~2.6 % [추론] |
| A3 | SmartBFT `controller.go`, `pkg/api`; Fabric `smartbft/egress.go` | `MarshalOrPanic` 0.7~1.2 % | (N−2)/(N−1) = 최대 약 1 % |
| A4 | Fabric `cluster/stream.go`, `metrics.go` | 고루틴 생성 전체 약 1 %, `operateWithTimeout` 자체 0.6 % 이하 | 1 % 미만 [추론] |

프로파일은 20초짜리라 0.05초(표본 5개) 단위의 값은 오차가 크다. 위 숫자는 크기를 가늠하는 용도다.

## 2. 항목별 분석과 수정 계획

### 2.1 A1. 로그 연산

**현재 코드 [코드]**

| 위치 | 내용 |
|---|---|
| SmartBFT `internal/bft/controller.go` L363 `ProcessMessages` | 받은 메시지마다 `Debugf("... %s", MsgToString(m))`. 인자가 먼저 계산되므로 디버그가 꺼져 있어도 문자열을 만든다 |
| SmartBFT `internal/bft/view.go` L437 `processMsg` | 같은 메시지를 view 고루틴에서 한 번 더 문자열로 만든다 |
| SmartBFT `internal/bft/util.go` L723 `MsgToString` | prepare 와 commit 은 `m.String()` (protobuf 텍스트 변환)으로 간다. commit 은 서명 바이트까지 변환한다 |
| SmartBFT `internal/bft/view.go` L1222~1226 `handlePrevSeqMessage` | 이미 전달한 순번의 prepare·commit 마다 `fmt.Sprintf` 두 번을 한 뒤 `Debugf` 에 넘긴다 |
| Fabric `orderer/common/cluster/stream.go` L101~112 `sendMessage` | 보내는 메시지마다 `fmt.Sprintf` + `requestAsString` 으로 문자열을 만들고, 실패했을 때만 Warn, 아니면 `Debug` 에 넘긴다 |

- `MsgToString` 은 orderer CPU 의 2.2~3.9 % 다 [측정]. 전부 protobuf 텍스트 변환(`prototext`)이다.
- `sendMessage` 의 로그 문자열은 16노드 리더 프로파일에서 1.2 % 다 [측정]. 다른 프로파일에서는 표본에 잡히지 않았다.
- Fabric 이 SmartBFT 에 넘기는 로거(`flogging.FabricLogger` → zap `SugaredLogger`)는 수준이 꺼져 있으면 포맷하기 전에
  돌아간다(`zap/sugar.go` L349) [코드]. 따라서 인자만 늦게 계산되게 하면 된다.

**이미 되어 있는 것 [코드]:** Fabric `rpc.go` L78, `clusterservice.go` `handleMessage` 는 `IsEnabledFor` 로 막혀 있다. 손대지 않는다.

**수정**

1. SmartBFT: `fmt.Stringer` 를 구현한 작은 타입(`msgString{m}`)을 만들어 `Debugf` 에 `MsgToString(m)` 대신 넘긴다. 로거가
   실제로 포맷할 때만 `String()` 이 불린다. `handlePrevSeqMessage` 의 `Sprintf` 두 번도 같은 방식으로 늦춘다.
   `api.Logger` 인터페이스는 바꾸지 않는다.
2. Fabric: `sendMessage` 에서 문자열은 실패했을 때와 디버그가 켜져 있을 때만 만든다.

**로그 출력:** 켜져 있을 때 나오는 문자열은 글자 하나까지 같다. 인자를 항상 포맷하는 로거를 쓰는 응용에서는 지금과
똑같이 동작한다(이득만 없다).

**안전성:** 합의 상태를 읽거나 쓰지 않는다. 영향 없음.

**테스트:** (1) 포맷하지 않는 로거에서 `String()` 이 한 번도 불리지 않는다. (2) 디버그를 켰을 때 출력이 수정 전 문자열과
같다. (3) `ProcessMessages` 벤치마크(할당 수 전후).

### 2.2 A2. Commit 서명 검증

**현재 코드 [코드]** (`internal/bft/view.go`)

- `stepCommits` L959~: 슬롯에 쌓인 commit 을 **모두** 꺼내 하나씩 고루틴(L974)으로 `verifyVote` L1298 →
  `Verifier.VerifyConsenterSig` L1305 를 돌린다. 결과는 `verifiedSigs` 채널로 돌아와 `acceptVerifiedSig` L689 가 받는다.
- `acceptVerifiedSig` L691: 서명을 Quorum−1 개까지만 받고 나머지는 버린다.

**이미 되어 있는 것 [코드]** — 다시 구현하지 않는다.

| 요구 | 현재 |
|---|---|
| 같은 서명의 중복 검증 방지 | `voteSet.registerVote` (`util.go` L126)가 슬롯마다 보낸 노드당 한 표만 받는다. 같은 노드의 두 번째 commit 은 검증까지 가지 않는다 |
| 정족수 뒤 검증 중단 | 슬롯이 `slotCommitted` 가 되면 `stepWindow` 가 `stepCommits` 를 부르지 않는다(L601~603). 그 뒤 도착한 commit 은 큐에 남고 검증되지 않는다 |
| 완료된 순번 | 전달된 순번의 commit 은 `handlePrevSeqMessage` 로 가고 검증하지 않는다 |

**남아 있는 낭비 [측정]:** 정족수가 차기 **전에** 도착한 commit 은 전부 검증한다. 검증이 끝나길 기다리는 사이, 또는 이
노드가 prepared 가 되기 전에 쌓인 것들이다.

| 노드 수 | 필요한 검증 (Quorum−1) | 순번·노드당 실제 검증 | 초과 |
|---:|---:|---:|---:|
| 4 | 2 | 2.47~2.57 | 약 20 % |
| 8 | 5 | 5.97~6.04 | 약 17 % |
| 16 | 10 | 12.35~12.47 | 약 20 % |

W=1 과 W=4 가 같다. 원본 SmartBFT 의 `processCommits` 도 같은 방식이다. 또 view 가 중단돼도 이미 뜬 고루틴은 서명
검증을 끝까지 한다.

**수정 — 필요한 만큼만 검증**

```
지금:   도착한 commit 전부 → 고루틴 → 검증 → 유효한 것 중 Quorum−1 개만 사용
수정:   (모은 유효 서명 + 검증 중인 수) < Quorum−1 인 동안만 큐에서 꺼내 검증
        검증 결과는 성공·실패 모두 view 고루틴에 알림 → 실패면 큐의 다음 commit 을 검증
        나머지 commit 은 큐에 그대로 둔다
```

1. 슬롯에 "검증 중인 수"를 둔다. `stepCommits` 는 모자란 만큼만 고루틴을 띄운다.
2. `verifyVote` 는 실패도 `verifiedSigs` 로 알린다(지금은 성공만). 다이제스트 비교는 고루틴을 띄우기 전에 view
   고루틴에서 한다.
3. `verifyVote` 는 서명 검증을 시작하기 전에 view 가 중단됐는지, 슬롯이 끝났는지 확인하고 그렇다면 검증하지 않는다.

**안전성**

- **정족수:** 커밋 조건은 그대로 "서로 다른 노드의 유효한 서명 Quorum−1 개 + 자기 서명"이다. 검증하지 않은 서명은 지금도
  쓰이지 않는다.
- **전달되는 증명:** `Decide` 로 넘어가는 서명 수(Quorum)와 내용이 같다. Fabric 블록 서명 정책, 체크포인트, View Change 가
  쓰는 마지막 결정의 서명이 달라지지 않는다.
- **Byzantine:** 잘못된 서명을 보낸 노드가 있으면 그 실패를 받은 뒤 큐의 다음 commit 을 검증한다. 네트워크 왕복이 아니라
  검증 한 번(약 0.1~0.4 ms [측정])만큼 늦어질 뿐이고, 정직한 노드의 commit 이 Quorum−1 개 이상 오므로 멈추지 않는다. 실패를
  알리지 않으면 "검증 중인 수"가 줄지 않아 슬롯이 멈출 수 있으므로, 모든 실패 경로가 결과를 돌려주는지를 테스트로 확인한다.
- **Assist, WAL 복구:** Assist commit 도 같은 큐로 들어오므로 뒤처진 노드의 따라잡기는 그대로다. WAL 에 쓰는 내용과 시점은
  바뀌지 않는다. 복구된 슬롯도 같은 `stepCommits` 를 탄다.
- **메시지:** 보내는 메시지는 하나도 달라지지 않는다.

**테스트:** (1) commit N−1 개가 먼저 쌓인 뒤 prepared 가 되면 `VerifyConsenterSig` 가 정확히 Quorum−1 번 불린다. (2) 앞쪽
commit 의 서명이 잘못됐을 때 다음 commit 으로 채워 커밋한다. (3) 잘못된 서명 뒤에 늦게 도착한 commit 으로 커밋한다.
(4) 검증 중 view 중단: 고루틴이 남지 않는다. (5) W=1, W=4 통합 테스트 전체(Byzantine, 크래시, View Change 포함)와 `-race`.

**예상:** 검증 횟수 16~20 % 감소(결정적). CPU 로는 1.0~2.6 % [추론].

### 2.3 A3. 메시지 직렬화

**현재 코드 [코드]**

- SmartBFT `controller.go` L1240 `BroadcastConsensus`: 대상 노드마다 `SendConsensus(node, m)` 을 부른다.
- Fabric `egress.go` L62 `SendConsensus` → L88 `bftMsgToClusterMsg`: 부를 때마다 `MarshalOrPanic(m)`.
- 그래서 broadcast 한 번에 같은 메시지를 N−1 번 직렬화한다. 순번당 리더는 pre-prepare(약 31 KB) N−1 번, 모든 노드는
  prepare 와 commit 을 각각 N−1 번이다. 16노드 리더는 순번마다 31 KB 버퍼를 15개 만든다.
- `MarshalOrPanic` 은 CPU 의 0.7~1.2 % 다 [측정]. 할당과 GC 에 주는 부담은 따로 잰 적이 없다.

**수정**

1. SmartBFT `pkg/api`: 선택적 인터페이스를 추가한다(`PipelineAssembler`, `PipelineVerifier` 와 같은 방식).
   `BroadcastConsensus(targets []uint64, m *protos.Message)`. `Controller.BroadcastConsensus` 는 `Comm` 이 이를 구현하면 한 번만
   부르고, 아니면 지금처럼 노드마다 보낸다. 대상 목록은 지금과 같은 `NodesList`(자기 제외)다.
2. Fabric `Egress`: 이 메서드를 구현한다. 한 번 직렬화한 바이트를 대상마다 새로 만든 `ConsensusRequest` 가 함께 가리킨다.

**불변성과 동시성**

- 직렬화는 `BroadcastConsensus` 가 불린 시점에 한 번 한다. 포인터를 키로 한 캐시는 쓰지 않는다(보낸 뒤 메시지를 고치면
  낡은 바이트가 나갈 수 있어서다).
- 공유하는 것은 바이트 슬라이스뿐이고 그 뒤로 쓰는 곳이 없다. `rpc.go` `SendConsensus` → `stream.Send` → gRPC 직렬화는 읽기만
  한다 [코드]. `Egress` 에 상태를 두지 않으므로 여러 고루틴(view, view changer, heartbeat)이 동시에 불러도 된다.
- 받는 쪽이 보는 바이트는 지금과 같다. 메시지 형식, 인증(스트림 인증, TLS 바인딩) 변경 없음.

**남는 것:** gRPC 가 스트림마다 `StepRequest` 를 다시 직렬화한다(대상마다 복사 한 번). 스트림 계층을 바꿔야 해서 이번 범위에
넣지 않는다.

**테스트:** SmartBFT — 구현한 `Comm` 에는 한 번, 아닌 `Comm` 에는 노드마다, 대상 집합 동일. Fabric — 대상마다 받는 바이트가
수정 전과 같고 직렬화가 한 번이다. `-race`.

**예상:** 직렬화 횟수 N−1 → 1(결정적). CPU 최대 약 1 %, 리더의 할당 감소 [추론].

### 2.4 A4. 타이머·고루틴

**현재 코드 [코드]** (Fabric `orderer/common/cluster`)

- `stream.go` L163 `operateWithTimeout`: 메시지 하나를 보낼 때마다 타이머, 채널, `WaitGroup`, 고루틴, 클로저 두 개를 만든다.
  스트림마다 보내는 고루틴(`serviceStream` L125)이 이미 있는데 그 안에서 또 고루틴을 띄운다.
- `stream.go` L79, L119 → `metrics.go` L130, L139: 메시지마다 `With("host", …)` 를 세 번 불러 라벨 달린 메트릭을 찾는다.
- SmartBFT 쪽에서 메시지마다 생기는 고루틴은 commit 검증뿐이다. A2 로 필요한 만큼만 뜨게 된다. 검증은 병렬이어야 하고
  고루틴 생성 비용(1 µs 수준)은 ECDSA 검증(100 µs 수준)에 비해 작아서 풀로 바꾸지 않는다.

**측정:** 고루틴 생성(`runtime.newproc`)은 전체에서 약 1 % 이고 여기에는 commit 검증과 gRPC 것이 섞여 있다.
`operateWithTimeout` 자체는 0.6 % 이하다 [측정]. 노드 하나가 보내는 합의 메시지는 16노드 W=4 에서 초당 약 400~500개라
[추론] 절대량이 작다.

**수정 (두 커밋으로 나눈다)**

- **A4-a (위험 낮음):** 스트림을 만들 때 라벨 달린 메트릭을 한 번 찾아 두고 쓴다.
- **A4-b (위험 중간):** 스트림마다 전송 전용 고루틴 하나와 재사용 타이머 하나를 둔다. `serviceStream` 이 요청을 넘기고
  결과나 타임아웃을 기다린다.

**유지해야 하는 동작과 확인 방법**

| 동작 | 지금 | 수정 뒤 |
|---|---|---|
| 타임아웃 | `report(errTimeout)`, 경고 로그, `Cancel`, 진행 중이던 전송이 끝날 때까지 기다림 | 같다. 순서도 같다 |
| 전송 실패 | `report(err)`, `Cancel(err)` | 같다 |
| 스트림 중단·comm 종료 | `serviceStream` 이 끝난다 | 같다. 끝날 때 전송 고루틴도 닫는다(누수 없음) |
| 큐 가득 참 | 합의 메시지는 버리고 스트림을 끊는다 | 손대지 않는다 |
| 재연결 | `rpc.go` 가 끊긴 스트림을 지우고 새로 만든다 | 손대지 않는다 |

이 코드는 Raft 도 쓰는 공용 코드다. `Recv` 쪽 `operateWithTimeout` 은 운영 경로에서 쓰이지 않으므로 [코드] 그대로 둔다.

**테스트:** `cluster` 패키지의 기존 테스트(타임아웃, 중단, 오버플로, 낡은 스트림) 전부 + 추가: 타임아웃 뒤 전송이 끝나야
돌아온다, 스트림이 끝나면 고루틴 수가 원래대로 돌아온다, 타이머 재사용 중 이전 타임아웃이 다음 전송에 새지 않는다. `-race`.

**예상:** CPU 1 % 미만 [추론]. **네 항목 중 효과가 측정되지 않아 빠질 가능성이 가장 높다.** 특히 A4-b 는 위험에 비해
이득이 작아, 측정에서 차이가 없으면 넣지 않는다.

## 3. 범위 밖에서 찾은 것 (구현하지 않는다)

- SmartBFT `Controller.leaderID()` → `blacklist()` (`controller.go` L187): 받은 메시지마다 두 번, 체크포인트 메타데이터를
  역직렬화한다. CPU 의 0.6~2.0 % [측정]. A1~A4 어디에도 속하지 않아 손대지 않는다. 원하시면 A5 로 추가한다.
- gRPC 의 스트림별 재직렬화(2.3절), 트랜잭션 수신 경로(보고서 7절 C1), view 고루틴 순서(B1), WAL 그룹 커밋(B2)은 Phase 2
  이후다.

## 4. 구현 순서

각 항목은 독립된 브랜치와 커밋이다. 측정이 끝난 뒤 채택한 것만 합친다.

| 순서 | 저장소 | 브랜치 | 내용 |
|---|---|---|---|
| 1 | SmartBFT | `perf/lazy-log` | A1 (SmartBFT 쪽) |
| 2 | SmartBFT | `perf/commit-verify` | A2 |
| 3 | SmartBFT | `perf/broadcast-once` | A3 (인터페이스와 `Controller`) |
| 4 | Fabric | `perf/lazy-log` | A1 (`stream.go` 로그) |
| 5 | Fabric | `perf/broadcast-once` | A3 (`Egress`), 3 에 의존 |
| 6 | Fabric | `perf/stream-reuse` | A4-a, A4-b (커밋 둘) |

- SmartBFT 는 지금까지와 같이 PR(rebase 후 merge), 게이트 전부 통과가 조건이다. Fabric 브랜치는 `s-xoxo/fabric` 에만 올린다.
- 프로토콜을 바꾸지 않으므로 **플래그는 두지 않는다.** 전후 비교는 빌드(이미지)를 나눠서 한다.

## 5. 검증

| 단계 | 내용 |
|---|---|
| SmartBFT 게이트 | build, vet, lint 0건, mock 생성 일치, 단위 `-race`, 통합 테스트, 통합 `-race` (항목마다, 전체 적용본에도) |
| Fabric | `orderer/common/cluster`, `orderer/consensus/smartbft` 단위 테스트 `-race`, 기존 smartbft 통합 테스트 |
| 장애 복구 | 전체 적용 이미지로 4노드 W=4 `follower-crash`, `leader-crash` 셀: 복구 여부, View Change 횟수, 블록 높이·해시 일치 |
| 합의 안전성 | SmartBFT 통합 테스트의 Byzantine·분할·재시작·View Change·재구성 시나리오 (W=1, W=4). A2 는 2.2절의 전용 테스트 추가 |

## 6. 측정 설계

**조건(지정하신 대로):** orderer 4·8·16, Pipeline Depth 1·4, RTT 50 ms, MaxMessageCount 10, backlog 400, 40초, 조건마다 5회.
5차 측정과 같은 하네스(`bench/fabric/cell.sh`), 같은 장비다.

**빌드 6종:** 기준(지금 코드), A1 만, A2 만, A3 만, A4 만, 전부. 6조건 × 6빌드 × 5회 = **180셀**, 셀당 약 70초 [측정] →
약 3.5시간. 시간에 따른 장비 상태 변화가 한 빌드에 몰리지 않게, 한 회차 안에서 빌드를 돌아가며 잰다.

| 지표 | 출처 |
|---|---|
| TPS, blocks/s | Caliper, orderer 로그 (기존) |
| 블록당 CPU, 전체 orderer CPU | 컨테이너 cgroup `cpu.stat` (기존) |
| Commit 서명 검증 횟수 | 트레이스 `sigv` (기존) |
| 메시지 직렬화 횟수·바이트 | 트레이스 이벤트 추가 (`egress.go`) |
| 할당량, GC CPU, 고루틴 수, 스케줄링 지연 | Go `runtime/metrics` 를 1초마다 트레이스에 기록 (추가) |
| Proposal-to-Deliver, Prepare·Commit 정족수 인지 지연 | 트레이스 (기존) |

- 추가 계측은 지금까지처럼 `diag/trace` 브랜치(로컬 전용)에만 넣는다. 제품 브랜치에는 들어가지 않는다.
- 트레이스 자체의 부담이 결과를 흐릴 수 있으므로, **트레이스 없는 빌드로 기준과 전체 적용만 한 번 더** 잰다
  (6조건 × 2빌드 × 5회 = 60셀, 약 1.2시간). TPS 결론은 이쪽 숫자로 쓴다.
- 기준과 전체 적용은 8·16노드 W=4 에서 CPU 프로파일도 받는다(4셀).
- 합계 약 250셀, 5시간 안팎. 그동안 이 장비에서 다른 빌드나 테스트는 돌리지 않는다.

**보고 방식:** 5회의 중앙값과 최소~최대를 같이 적는다. 항목별 개선율 = 기준 대비 중앙값 변화. 노드 수에 따른 유지율 =
8노드/4노드, 16노드/8노드의 TPS 비를 전후로 비교한다. 차이가 반복 편차 안이면 "구분되지 않음"이라고 쓴다.

## 7. 채택·제외 기준

- **제외:** 게이트나 장애 복구 검증에서 하나라도 실패하고 원인을 고치지 못한 변경. 또는 아래 어느 지표도 반복 편차를 넘어
  좋아지지 않은 변경.
- **채택:** 안전성 검증을 모두 통과하고, (1) 그 항목이 겨냥한 횟수(검증·직렬화·할당)가 설계대로 줄었으며 (2) 블록당 CPU 와
  TPS 가 나빠지지 않은 변경.
- TPS 가 올랐다고 쓰는 것은 차이가 5회의 최소~최대 범위를 벗어날 때만이다.

## 8. 승인받을 사항

1. **플래그 없이 적용한다.** 프로토콜 변경이 아니고, 기본 동작(보내는 메시지, 전달 결과)이 같기 때문이다.
2. **A3 는 SmartBFT 공개 API 에 선택적 인터페이스를 하나 추가한다.** Fabric 만 고치는 방법(포인터 캐시)은 안전하지 않아
   권하지 않는다.
3. **A4 는 A4-a, A4-b 로 나눠 구현하고, A4-b 는 측정에서 차이가 없으면 뺀다.**
4. **측정 규모:** 트레이스 180셀 + 트레이스 없는 확인 60셀 + 프로파일·장애 셀, 약 5시간.
5. **채택 기준은 7절**대로 한다(TPS 가 구분되지 않아도 CPU·횟수가 줄면 채택).
6. `leaderID`/`blacklist` (3절)는 이번에 하지 않는다.
