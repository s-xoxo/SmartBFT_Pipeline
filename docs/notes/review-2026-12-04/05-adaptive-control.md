# 05. 적응형 배치 및 파이프라인 제어 (질문 27~33)

- 작성일: 2026-12-04. 심사자(SCIE 저널 referee) 관점의 비판적 검토다. 옹호 문서가 아니다.
- 기준 코드: `SmartBFT` main `69c93043`, Fabric 포크 `wt-fabric-pipeline` `feat/smartbft-pipeline` `523f5eee5b`.
- 방법: 코드와 문서를 읽기만 했다. 빌드, 테스트, 벤치는 돌리지 않았다. 따라서 "코드에서 유도" 라고 적은 항목은 실행으로 확인한 것이 아니다.
- 성능 수치는 전부 `SmartBFT_Pipeline/results/` 아래 파일에서 옮겼고 파일과 절을 적었다. 근거를 찾지 못한 것은 **미확인**으로 적었다.
- 링크는 `/Users/liam/Desktop/smartbft` 기준 상대 경로다.

먼저 결론을 적는다.

1. 배치 제어기(`BatchTuner`)와 깊이 제어기(`DepthGovernor`)는 둘 다 코드로 존재하고 테스트가 있다. 둘 다 기본값은 꺼짐이다.
2. 둘 다 **리더 혼자 쓰는 지역 휴리스틱**이다. 메시지도, 팔로워의 검증도, 합의된 상태도 없다. "프로토콜" 이라고 부를 근거가 코드에 없다.
3. 배치 제어기는 설정한 `RequestBatchMaxCount` **이하에서만** 움직인다. 처리량에서 정적 설정을 넘을 방법이 구조적으로 없다.
4. 측정에서 적응형이 정적 설정을 이긴 셀은 없다. 한 번은 크게 졌고(수정 전 W=4), 수정 뒤에는 편차 안에서 같다. 깊이 제어기는 이득을 보인 셀이 하나도 없다.
5. 동적 부하(step, ramp, burst) 실험은 저장소 어디에도 없다. 적응형 제어의 존재 이유를 시험한 적이 없다는 뜻이다.

---

## 27. 적응형 배치 크기 제어는 실제로 구현되어 있는가

### 판정

| 대상 | 판정 | 기본값 | 근거 |
|---|---|---|---|
| 배치 건수 C (`MaxMsgCount`) 조절 | 구현 완료 | 꺼짐 | [batchtuner.go:370](SmartBFT/internal/bft/batchtuner.go#L370) `OnDecision`, [config.go:129](SmartBFT/pkg/types/config.go#L129) |
| 배치 타임아웃 T 조절 | 구현 완료 | 꺼짐 | [batchtuner.go:441](SmartBFT/internal/bft/batchtuner.go#L441) (R2), [batchtuner.go:450](SmartBFT/internal/bft/batchtuner.go#L450) (R3) |
| 배치 바이트 S 조절 | 미구현 (의도적으로 고정) | — | `SFixed: c.RequestBatchMaxBytes` [batchtuner.go:108](SmartBFT/internal/bft/batchtuner.go#L108), `apply` 가 항상 `MaxSizeBytes: t.cfg.SFixed` 로 쓴다 [batchtuner.go:556](SmartBFT/internal/bft/batchtuner.go#L556) |
| 파이프라인 깊이 조절 (`DepthGovernor`) | 구현 완료 | 꺼짐 | [depthgovernor.go:52](SmartBFT/internal/bft/depthgovernor.go#L52), [config.go:130](SmartBFT/pkg/types/config.go#L130) |
| 팔로워가 배치 파라미터를 검증하는 "프로토콜" | 미구현 (설계에도 없음) | — | 설계 문서 §2.2, §11 ([design-adaptive-batch.md](SmartBFT_Pipeline/docs/notes/design-adaptive-batch.md)) |
| 튜너 파라미터(K, γ 등)를 Fabric 에서 바꾸는 경로 | 미구현 | — | `BatchTunerConfig` 는 "tests/benchmarks" 용 [consensus.go:34](SmartBFT/pkg/consensus/consensus.go#L34). Fabric 은 불리언 둘만 넘긴다 [pipeline.go:25](wt-fabric-pipeline/orderer/consensus/smartbft/pipeline.go#L25) |

"구현 완료" 는 코드와 테스트가 있다는 뜻이지 효과가 입증됐다는 뜻이 아니다. 효과는 33번에서 따진다.

### 기본값

- 라이브러리: `AdaptiveBatch: false`, `AdaptiveDepth: false` ([config.go:129-130](SmartBFT/pkg/types/config.go#L129)).
- Fabric: `orderer.yaml` 의 `Consensus.AdaptiveBatch: false`, `Consensus.AdaptiveDepth: false` ([orderer.yaml:353](wt-fabric-pipeline/sampleconfig/orderer.yaml#L353), [orderer.yaml:358](wt-fabric-pipeline/sampleconfig/orderer.yaml#L358)). 채널 설정이 아니라 **orderer 로컬 옵션**이다. 모든 consenter 가 같은 값을 갖는지 강제하는 장치는 없다(주석으로만 요구한다, [orderer.yaml:342](wt-fabric-pipeline/sampleconfig/orderer.yaml#L342)).
- `Validate()` 에 `AdaptiveBatch`, `AdaptiveDepth` 에 관한 규칙은 없다 ([config.go:142-227](SmartBFT/pkg/types/config.go#L142)).

### 어느 노드에서 도는가

- 튜너 객체는 플래그가 켜진 **모든 노드**에 만들어진다 ([consensus.go:513-521](SmartBFT/pkg/consensus/consensus.go#L513)). 그러나 호출되는 곳은 리더 경로뿐이다.
  - 제안 시 `OnBatch` / 빈 배치 시 `OnIdle`: [controller.go:573-589](SmartBFT/internal/bft/controller.go#L573) (`propose`).
  - 결정 시 `OnDecision`: [controller.go:714-718](SmartBFT/internal/bft/controller.go#L714) (`decide`, `iAmTheLeader` 일 때만).
- 리더가 바뀌면 새 리더의 튜너는 `Reset()` 으로 (CInit, T0) 에서 다시 시작한다 ([controller.go:441-445](SmartBFT/internal/bft/controller.go#L441), [batchtuner.go:469](SmartBFT/internal/bft/batchtuner.go#L469)). 학습한 상태는 리더 사이에 전달되지 않는다.
- `DepthGovernor` 는 `AdaptiveDepth && depth > 1` 일 때만 만들어지고 ([consensus.go:494-496](SmartBFT/pkg/consensus/consensus.go#L494)), 리더의 `decide` 안 `governTokens` 에서만 호출된다 ([controller.go:721](SmartBFT/internal/bft/controller.go#L721)).

### 무엇을 바꾸는가

- 쓰기 경로는 `apply` 하나다 ([batchtuner.go:536-558](SmartBFT/internal/bft/batchtuner.go#L536)). `Batcher.SetBatchParams` 로 `BatchParams{MaxMsgCount, MaxSizeBytes, Timeout}` 을 원자적으로 바꾸고 ([batcher.go:93-105](SmartBFT/internal/bft/batcher.go#L93)), 다음 `NextBatch` 가 그 스냅숏을 읽는다 ([batcher.go:59](SmartBFT/internal/bft/batcher.go#L59)).
- **범위가 핵심이다.** `TunerConfigFromConfiguration` ([batchtuner.go:92-125](SmartBFT/internal/bft/batchtuner.go#L92)):
  - `CCap = min(RequestBatchMaxCount, RequestPoolSize / W)`, `CMin = 1`, `CInit = ⌈CCap/4⌉`.
  - `T0 = RequestBatchMaxInterval`, `TMin = T0/4`(최소 1 ms), `TMax = max(T0, min(4·T0, RequestForwardTimeout/4))`.
  - 즉 C 는 운영자가 정한 정적 값 **이하**에서만 움직이고, 시작점은 그 1/4 이다. 정적 설정 밖으로 나갈 수 있는 것은 T 뿐이다([T0/4, 4·T0]).
- 측정 환경(Fabric, `MaxMessageCount 100`, `RequestBatchMaxInterval 50 ms`)에서는 C ∈ [1, 100], 시작 25, T ∈ [12.5 ms, 200 ms] 가 된다(코드에서 유도. 진단 로그의 첫 줄 "max count 25, timeout 50ms (RESET)" 과 일치한다: [tuner-orderer1.txt](SmartBFT_Pipeline/results/2026-12-03-fabric-first/diag/tuner-orderer1.txt) 1행).

### 남아 있는 잘못된 주석

[config.go:90-91](SmartBFT/pkg/types/config.go#L90) 은 `PipelineDepthMax` 에 대해 "pipelining, which is not implemented yet: the field is plumbing only", [config.go:94](SmartBFT/pkg/types/config.go#L94) 는 `AdaptiveBatch` 에 대해 "Not implemented yet: the field is plumbing only" 라고 적혀 있다. 코드는 구현되어 있으므로 주석이 틀렸다. 공개 저장소를 심사자가 열면 "미구현" 이라는 문장을 먼저 본다.

---

## 28. 어떤 신호를 쓰고, 제어 법칙은 정확히 무엇인가

### 입력 신호

| 신호 | 출처 | 쓰는 곳 |
|---|---|---|
| 배치가 가득 찼는가 `full` | 표본의 `n >= MaxMsgCount \|\| bytes >= MaxSizeBytes` 를 **재계산** [batchtuner.go:392](SmartBFT/internal/bft/batchtuner.go#L392) | R1 |
| 충만율 φ = n / MaxMsgCount | [batchtuner.go:393](SmartBFT/internal/bft/batchtuner.go#L393) | R2, R3, R4 |
| 풀의 대기 요청 수 `Waiting()` (예약된 in-flight 요청 제외) | [requestpool.go:328-333](SmartBFT/internal/bft/requestpool.go#L328) | R1 의 조건, G2 의 차단 조건 |
| 가장 오래 기다린 요청의 나이 `OldestWaitingAge()` | [requestpool.go:337-347](SmartBFT/internal/bft/requestpool.go#L337) | G1 |
| 라운드 지연 = 리더가 제안한 시각부터 리더가 결정한 시각까지 | [batchtuner.go:378](SmartBFT/internal/bft/batchtuner.go#L378) | G2 (EWMA 와 그 창 최솟값) |
| 마지막 배치 뒤의 유휴 시간 | [batchtuner.go:348](SmartBFT/internal/bft/batchtuner.go#L348) | R5 |

쓰지 **않는** 신호: 처리량(TPS), 도착률, 네트워크 RTT, WAL 쓰기 지연, 팔로워 뒤처짐, 클라이언트 종단 지연. 전부 리더 한 대가 자기 풀과 자기 시계로 보는 값이다.

### 상태 변수

`BatchTuner` 구조체 ([batchtuner.go:266-292](SmartBFT/internal/bft/batchtuner.go#L266)): 현재 `c`, `t`; 지연 추정 `lFast`(EWMA), `lWindow`(최근 `RefWindow` 개의 EWMA 값); `decisions`; 연속 계수 `fullStreak`, `hiStreak`, `loStreak`; 천장 기억 `cCeil`, `cCeilLeft`; `lastBatchAt`, `lastRelaxAt`; 제안별 표본 `inFlight []batchSample`; 파라미터 세대 `gen`.

### 상수 (기본값, [batchtuner.go:70-80](SmartBFT/internal/bft/batchtuner.go#L70) 과 [batchtuner.go:104-124](SmartBFT/internal/bft/batchtuner.go#L104))

| 이름 | 값 | 뜻 |
|---|---|---|
| `Up` | 1.25 | 올림 배수 |
| `Down` | 0.75 | 내림 배수 |
| `K` | 3 | 같은 증거가 연속으로 필요한 결정 수 |
| `PhiLo`, `PhiHi` | 0.25, 0.75 | 충만율 dead band 의 양 끝 |
| `Alpha` | 0.3 | 지연 EWMA 가중치 |
| `Gamma` | 2.0 | G2 임계 배수 |
| `RefWindow` | 100 | 기준 지연을 뽑는 창(결정 수). 이만큼 쌓이기 전에는 G2 가 꺼져 있다 |
| `ThetaA` | 0.5 | G1 임계 = `ThetaA × RequestForwardTimeout` |
| `IdleAfter` | 10 × T0 | 유휴 완화 간격 |
| `CeilHold` | 10 × K = 30 | G2 가 걸린 뒤 C 천장을 기억하는 결정 수 |

### 법칙 (결정 1건마다, `OnDecision` [batchtuner.go:370-465](SmartBFT/internal/bft/batchtuner.go#L370))

평가 순서가 곧 우선순위다.

0. 표본 찾기. 결정 순번으로 자기가 제안한 표본을 꺼낸다 ([batchtuner.go:373](SmartBFT/internal/bft/batchtuner.go#L373), `takeSample` [batchtuner.go:484](SmartBFT/internal/bft/batchtuner.go#L484)). 없으면(WAL 에서 복원한 제안 등) 아무것도 하지 않는다.
1. 지연 갱신. `lFast ← α·latency + (1−α)·lFast`, 창에 넣고 `decisions++`, `cCeilLeft--` ([batchtuner.go:381-390](SmartBFT/internal/bft/batchtuner.go#L381)). 기준 지연 `lRef` 는 창 안 `lFast` 값들의 **최솟값**이다 ([batchtuner.go:511-520](SmartBFT/internal/bft/batchtuner.go#L511)).
2. **G1 (drain)**. `age ≥ ThetaA × ForwardTimeout` 이면 `(C, T) ← (CCap, TMin)` 로 바로 뛰고 끝낸다 ([batchtuner.go:399-404](SmartBFT/internal/bft/batchtuner.go#L399)). 연속 조건 K 도, 세대 검사도 없다.
3. **세대 검사**. 표본의 `gen` 이 현재 `gen` 과 다르면(파라미터를 바꾸기 전에 만든 배치) 여기서 끝낸다 ([batchtuner.go:405-409](SmartBFT/internal/bft/batchtuner.go#L405)).
4. **G2 (지연 가드)**. `backlog == 0 && decisions ≥ RefWindow && lRef > 0 && lFast > γ·lRef && C > CMin` 이면 `cCeil ← C`, `cCeilLeft ← CeilHold`, `C ← max(CMin, mulDown(C, 0.75))` ([batchtuner.go:415-421](SmartBFT/internal/bft/batchtuner.go#L415)). **K 연속 조건이 없다.** 한 번의 판정으로 내린다.
5. **R1 (성장)**. 배치가 가득 찼으면 `fullStreak++`. `fullStreak ≥ K && backlog > 0` 이면 `C ← min(ceiling, mulUp(C, 1.25))`. `ceiling` 은 `cCeilLeft > 0` 인 동안 `cCeil`, 아니면 `CCap` ([batchtuner.go:424-436](SmartBFT/internal/bft/batchtuner.go#L424)).
6. **R2**. 가득 차지 않았고 φ ≥ 0.75 가 K 번 연속이면 `T ← min(TMax, 1.25·T)` ([batchtuner.go:441-449](SmartBFT/internal/bft/batchtuner.go#L441)).
7. **R3**. φ < 0.25 가 K 번 연속이면 `T ← max(TMin, 0.75·T)` ([batchtuner.go:450-458](SmartBFT/internal/bft/batchtuner.go#L450)).
8. **R4**. 0.25 ≤ φ < 0.75 이면 유지하고 연속 계수를 지운다 ([batchtuner.go:459-461](SmartBFT/internal/bft/batchtuner.go#L459)). 가득 찼지만 backlog 가 0 인 경우도 유지다.
9. **R5 (유휴 완화)**, `OnIdle` ([batchtuner.go:344-365](SmartBFT/internal/bft/batchtuner.go#L344)). 배치가 `IdleAfter` 동안 없으면 `IdleAfter` 마다 한 걸음씩 (CInit, T0) 쪽으로 되돌린다. C 는 CInit 보다 클 때만 내린다.
10. **뷰 시작 시 Reset**. (CInit, T0) 로 돌아가고 추정값과 표본을 전부 버린다 ([batchtuner.go:469-480](SmartBFT/internal/bft/batchtuner.go#L469)).

`mulUp(c) = max(c+1, ⌈1.25c⌉)`, `mulDown(c) = min(c−1, ⌊0.75c⌋)` (1 미만으로는 안 내려감) ([batchtuner.go:561-571](SmartBFT/internal/bft/batchtuner.go#L561)). C ≤ 4 에서는 한 걸음이 ±1 이고 그 위에서는 곱셈이다.

성장 속도(코드에서 계산): CInit 25 에서 CCap 100 까지 25 → 32 → 40 → 50 → 63 → 79 → 99 → 100 의 7걸음, 걸음마다 가득 찬 결정 3개가 필요하므로 최소 21개의 가득 찬 결정이 든다. 진단 셀의 "처음 약 8 s 동안 C 가 25 → 99" ([fabric-first README §8](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md)) 와 맞는다.

### 법칙의 "세대" (세 번 바뀌었다)

| 세대 | 커밋 | 내용 | 바꾼 이유 |
|---|---|---|---|
| 1 | PR #3 `5ae45b7c` | 마지막 제안 1개만 기억. G2 는 backlog 와 무관하게 동작 | 최초 구현 ([progress.md](SmartBFT_Pipeline/docs/progress.md) 11행) |
| 2 | PR #13 `e9bb140a` | 순번별 표본 FIFO, 파라미터 세대 `gen`, 풀 신호에서 예약 요청 제외 | W>1 에서 지연이 결정 간격으로 재졌다. 고쳤지만 Fabric 결과는 그대로였다 ([fix-adaptive-batch-pipeline.md](SmartBFT_Pipeline/docs/pr/fix-adaptive-batch-pipeline.md)) |
| 3 | PR #15 `adafcdb5` | G2 에 `backlog == 0` 조건 추가 | G2 가 성장을 매번 되돌려 C 가 한 자릿수에 묶였다 ([fix-adaptive-batch-guard.md](SmartBFT_Pipeline/docs/pr/fix-adaptive-batch-guard.md)) |

설계 문서([design-adaptive-batch.md](SmartBFT_Pipeline/docs/notes/design-adaptive-batch.md), 2026-11-02, `d9d36397` 기준)는 1세대 법칙을 기술한다. §5.4 의 안정성 논증은 3세대 법칙에 맞춰 다시 쓰이지 않았다(31번).

### 코드에서 찾은 결함과 맹점

1. **바이트 한도로 닫힌 배치를 "가득 참" 으로 인식하지 못한다.** `NextRequests` 는 다음 요청이 바이트 한도를 넘길 때 `totalSize < maxSizeBytes` 인 채로 `full=true` 를 돌려준다 ([requestpool.go:373-377](SmartBFT/internal/bft/requestpool.go#L373)). 튜너는 풀의 `full` 을 받지 않고 `s.bytes >= MaxSizeBytes` 로 다시 계산하므로 ([batchtuner.go:392](SmartBFT/internal/bft/batchtuner.go#L392)) 이 배치는 가득 차지 않은 것으로 분류된다. 요청이 크고 건수가 적으면 φ < 0.25 가 되어 R3 가 T 를 줄인다. 원인은 타임아웃이 아닌데 타임아웃을 건드린다. 튜너 단위 테스트는 전부 10바이트 요청을 쓴다([batchtuner_internal_test.go](SmartBFT/internal/bft/batchtuner_internal_test.go)). 바이트 한도에 걸리는 테스트는 찾지 못했다.
2. **튜너가 보는 배치는 assembler 가 걸러내기 전의 것이다.** `OnBatch` 에 `nextBatch` 를 넘긴다 ([controller.go:588](SmartBFT/internal/bft/controller.go#L588)). 예약은 `RequestsFromProposal(proposal)` 로 한다 ([controller.go:594](SmartBFT/internal/bft/controller.go#L594)). assembler 가 일부를 뺀 경우 φ 가 실제보다 크다.
3. **리더 로테이션이 켜져 있으면 규칙이 한 번도 발동하지 않는다(코드에서 유도, 실행 미확인).** 라이브러리 기본값은 `LeaderRotation: true`, `DecisionsPerLeader: 3` 이다 ([config.go:107-131](SmartBFT/pkg/types/config.go#L107)). 리더가 될 때마다 `Reset()` 이 돌고 ([controller.go:441-445](SmartBFT/internal/bft/controller.go#L441)), 로테이션을 일으키는 결정에서는 `OnDecision` 을 부르기 전에 `return` 한다 ([controller.go:708-713](SmartBFT/internal/bft/controller.go#L708)). 한 임기에 `OnDecision` 은 많아야 2번이고 K = 3 이므로 R1~R3 는 발동할 수 없다. `decisions` 도 100 에 닿지 않아 G2 도 켜지지 않는다. 결과: `AdaptiveBatch=true` + 로테이션이면 C 는 CInit = ⌈CCap/4⌉ 에 **정적으로 고정**되고(G1 이 걸릴 때만 CCap), 정적 설정보다 배치가 4배 작다. 통합 테스트는 `LeaderRotation: false` 인 `fastConfig` 를 쓴다([test_app.go:45](SmartBFT/test/test_app.go#L45)). 설계 문서에 로테이션과의 상호작용은 없다. Fabric 은 로테이션을 금지하므로 Fabric 측정에는 영향이 없다 ([configverifier.go:185](wt-fabric-pipeline/orderer/consensus/smartbft/configverifier.go#L185)).
4. **G2 의 차단 조건 `backlog == 0` 은 요청 1건으로 뒤집힌다.** 히스테리시스가 없다. 중간 부하에서 결정 시점의 `Waiting()` 은 0 과 양수를 오간다. G2 는 0 일 때 내리고 R1 은 양수일 때 올린다. 이 경계에서의 거동을 분석하거나 측정한 자료는 없다(미확인).
5. **G2 가 켜지는 순간의 과도 현상.** `RefWindow` 가 차는 시점에 창 안의 최솟값이 부하 전의 값이면 바로 걸린다. PR #13 문서가 잔여 문제로 인정한다 ([fix-adaptive-batch-pipeline.md](SmartBFT_Pipeline/docs/pr/fix-adaptive-batch-pipeline.md)).

---

## 29. 배치 크기와 파이프라인 깊이는 독립인가, 함께 제어되는가

**독립이다. 공유 상태도, 공유 목적 함수도 없다.** 두 제어기는 서로의 존재를 모른다.

### DepthGovernor 의 법칙 ([depthgovernor.go](SmartBFT/internal/bft/depthgovernor.go) 전체 68줄)

- 상태: `max`(= `PipelineDepthMax`), `depth`(현재 유효 깊이), `sinceChange`.
- 신호: 팔로워 뒤처짐 `lag`. 리더의 low watermark 에서 팔로워가 마지막으로 투표한 순번까지의 거리의, 팔로워에 대한 **최댓값**이다 ([view.go:1368-1381](SmartBFT/internal/bft/view.go#L1368)). `3W` 를 넘게 뒤처진 팔로워는 계산에서 뺀다(`followerLagLimit = acceptDepth − depth` [util.go:775-777](SmartBFT/internal/bft/util.go#L775)).
- 법칙 ([depthgovernor.go:52-68](SmartBFT/internal/bft/depthgovernor.go#L52)):
  - 마지막 변경 뒤 `W` 번의 결정이 지나기 전에는 바꾸지 않는다(cooldown).
  - `lag ≥ W` 이고 `depth > 1` 이면 `depth ← depth / 2`.
  - `lag ≤ W/2` 이고 `depth < W` 이면 `depth ← depth + 1`.
  - 그 사이는 유지.
- 뷰가 시작되면 `Reset()` 으로 `W` 로 돌아간다 ([controller.go:432-436](SmartBFT/internal/bft/controller.go#L432)).
- 집행: 결정이 돌려주는 리더 토큰 중 `W − depth` 개를 **돌려주지 않고 쥔다**(`withheldTokens`, [controller.go:951-974](SmartBFT/internal/bft/controller.go#L951)). 깊이를 올릴 때 쥔 토큰을 푼다. 이미 진행 중인 제안은 취소하지 않는다.
- 목적: 주석이 "It has no throughput objective" 라고 명시한다 ([depthgovernor.go:22](SmartBFT/internal/bft/depthgovernor.go#L22)). 저자의 결정 문서도 "처리량 목표 함수와 무릎 탐색(AIMD on TPS)은 넣지 않는다. 논문에서는 '적응형 깊이' 를 독립 기여가 아니라 파이프라이닝의 운영 안전장치로 서술한다" 고 적는다 ([decisions-2026-12-03.md](SmartBFT_Pipeline/docs/notes/decisions-2026-12-03.md) "adaptive-depth 목적 판정").
- 관측: 메트릭이 없다. Info 로그 한 줄뿐이다 ([controller.go:959](SmartBFT/internal/bft/controller.go#L959)).

### 두 제어기 사이의 결합 (의도된 것이 아니라 부수적인 것)

| 결합 | 위치 | 문제 |
|---|---|---|
| `CCap = min(RequestBatchMaxCount, RequestPoolSize / W)` 에 **설정된** W 가 들어간다 | [batchtuner.go:93-96](SmartBFT/internal/bft/batchtuner.go#L93) | governor 가 유효 깊이를 1 로 낮춰도 CCap 은 그대로다. 깊이가 줄어 한 라운드에 더 실어야 할 때 C 의 상한이 따라 올라가지 않는다 |
| governor 가 토큰을 쥐면 라운드 겹침이 줄어 라운드 지연이 바뀐다 | [controller.go:962-971](SmartBFT/internal/bft/controller.go#L962) | 튜너의 G2 는 그 지연을 본다. 깊이가 바뀐 것을 "배치가 무거워졌다" 로 오인할 수 있다. 분석도 측정도 없다 |
| 둘 다 `decide` 의 같은 자리에서 차례로 불린다 | [controller.go:714-721](SmartBFT/internal/bft/controller.go#L714) | 호출 순서만 공유한다. 값은 주고받지 않는다 |
| 깊이가 줄면 풀에 대기 요청이 쌓여 `Waiting() > 0` 이 된다 | [requestpool.go:328](SmartBFT/internal/bft/requestpool.go#L328) | R1 이 C 를 올리고 G2 가 꺼진다. 우연히 "깊이 감소 → 배치 증가" 방향으로 움직이지만 설계된 것이 아니다 |

**둘을 동시에 켠 측정은 한 건도 없다.** `results/` 아래 `cell.json` 가운데 `adaptive_batch: true` 는 12개, `adaptive_depth: true` 는 4개이고 둘 다 true 인 셀은 0개다(셀 메타데이터를 직접 셌다). 둘을 함께 켠 통합 테스트도 찾지 못했다. 제목이 "파이프라이닝 **및** 적응형 배치" 라면 두 메커니즘의 상호작용은 논문의 중심 질문인데 다뤄지지 않았다.

깊이와 배치 크기가 같은 자원(한 라운드의 처리 용량)을 나눠 쓴다는 것은 저자의 측정이 이미 보여 준다. `MaxMessageCount 100`, backlog 400 에서 W=1 은 블록당 91.7~99.1건, W=4 는 41.1~48.0건이다([fabric-second README A1](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md)). 깊이를 올리면 배치가 저절로 작아진다. 이 관계를 제어에 쓰지 않는다.

---

## 30. AIMD, PID, EWMA 같은 알려진 기법인가, 새 정책인가

새 정책이 아니다. 알려진 부품의 조합이다. 규칙별로 가장 가까운 기존 기법을 적는다.

| 규칙 | 구현 | 가장 가까운 알려진 기법 | 정직한 평가 |
|---|---|---|---|
| R1 + G2 의 C 조절 | ×1.25 올림, ×0.75 내림 | **MIMD** (multiplicative increase, multiplicative decrease) | 문서는 "AIMD" 라고 부른다([progress.md](SmartBFT_Pipeline/docs/progress.md) 11행 "C: FULL+backlog AIMD", 설계 §5.4 "AIMD 톱니"). 코드는 올림도 곱셈이다 ([batchtuner.go:561-563](SmartBFT/internal/bft/batchtuner.go#L561)). C ≤ 4 에서만 +1 이다. **명칭이 틀렸다.** |
| `cCeil` / `CeilHold` | G2 가 걸린 C 를 30 결정 동안 상한으로 기억 | TCP 의 **ssthresh** | 설계 문서도 "TCP ssthresh 유사" 라고 인정한다(§5.4) |
| G2 의 판정 | 지연 EWMA 가 최근 창 최솟값의 γ배를 넘는가 | **지연 기반 혼잡 제어**. TCP Vegas 의 baseRTT, BBR 의 min-RTT 창, LEDBAT 의 base delay 와 같은 "최솟값을 기준으로 삼는" 구조 | 알려진 약점도 그대로 물려받았다. 기준이 "가벼운 상태의 지연" 이라 정상적인 고부하를 혼잡으로 오판한다. 실제로 그 문제가 측정에서 터졌다(31번) |
| `lFast` | α = 0.3 지수 이동 평균 | **EWMA** (TCP SRTT 추정과 같은 꼴) | 표준 |
| R2 / R3 / R4 | 충만율 문턱 둘, dead band, K 연속 조건 | **dead band 를 둔 문턱(bang-bang) 제어 + debounce** | 표준. 비례·적분·미분 항이 없으므로 PID 가 아니다 |
| G1 | 대기 나이가 문턱을 넘으면 최대 처리량 설정으로 점프 | **데드라인 기반 override** (admission/overload 제어의 비상 모드) | 표준 |
| R5 | 유휴 시 초기값 쪽으로 복귀 | TCP 의 idle 뒤 cwnd 축소(congestion window validation, slow-start restart) | 표준 |
| `gen` | 파라미터 변경 전에 만든 표본을 증거에서 제외 | 변경 뒤 한 왕복 동안 재판정을 막는 TCP 의 "한 RTT 에 한 번만 줄인다" 규칙 | 필요한 공학적 처리이나 새 개념은 아니다 |
| DepthGovernor | 뒤처짐이 크면 절반, 작으면 +1, cooldown | **AIMD 꼴의 창 제어**(이쪽이 실제 AIMD 다) + 수신자 뒤처짐에 따른 **흐름 제어/back-pressure** | 창을 수신자 상태로 줄이는 것은 TCP 의 수신 창과 같은 발상이다 |

설계 문서는 PID(목표 지연 추종)와 Little's law 기반 크기 계산을 검토하고 기각했다(§5.5). 기각 자체는 합리적일 수 있으나, 그 대안들과 **비교 측정한 자료는 없다**.

BFT 문헌에서의 적응형 배치(예: 부하에 따라 배치를 키우는 PBFT 계열의 기존 구현, 지연 목표 기반 배치)와의 차이를 논한 문서도 이 저장소에서 찾지 못했다(미확인. 선행 연구 대조는 다른 검토 문서의 범위다).

심사자가 물을 것: "이 조합의 어떤 점이 새로운가?" 현재 답할 수 있는 것은 "파이프라인 깊이 W>1 에서 표본을 순번으로 맞추고 세대로 거른다" 정도다. 이것은 버그 수정의 산물이지([fix-adaptive-batch-pipeline.md](SmartBFT_Pipeline/docs/pr/fix-adaptive-batch-pipeline.md)) 기여로 내세울 설계 원리가 아니다.

---

## 31. 진동을 무엇으로 막는가. 안정성 분석이 있는가

### 진동 억제 장치

| 장치 | 위치 | 한계 |
|---|---|---|
| K = 3 연속 증거 | R1, R2, R3 ([batchtuner.go:428](SmartBFT/internal/bft/batchtuner.go#L428), [L445](SmartBFT/internal/bft/batchtuner.go#L445), [L454](SmartBFT/internal/bft/batchtuner.go#L454)) | **G1 과 G2 에는 없다.** 내리는 쪽은 한 번에 움직인다 |
| dead band [0.25, 0.75) | R4 | T 에만 해당한다. C 에는 dead band 가 없다(가득 참 + backlog 여부의 이진 판정) |
| 범위 clamp | `apply` ([batchtuner.go:536-558](SmartBFT/internal/bft/batchtuner.go#L536)) | 유계성만 준다. 범위 안의 진동은 막지 못한다 |
| 천장 기억 30 결정 | [batchtuner.go:417](SmartBFT/internal/bft/batchtuner.go#L417), [L430-432](SmartBFT/internal/bft/batchtuner.go#L430) | 3세대 법칙에서는 G2 가 backlog 0 일 때만 걸리므로 천장이 세워지는 조건 자체가 좁아졌다 |
| 세대 `gen` | [batchtuner.go:405-409](SmartBFT/internal/bft/batchtuner.go#L405) | 변경 1회당 진행 중이던 표본만 거른다 |
| `RefWindow` 예열 | G2 조건 | 예열이 끝나는 순간의 과도 현상은 남아 있다 |
| `IdleAfter` 간격 | R5 | R3 와 R5 가 서로 반대로 움직이는 구간이 있다(아래) |
| governor: cooldown W 결정, 내림 문턱 W 와 올림 문턱 W/2 의 간격 | [depthgovernor.go:53-64](SmartBFT/internal/bft/depthgovernor.go#L53) | 3W 넘게 뒤처진 팔로워가 빠지면 바로 되올린다 |

### 안정성 "분석" 의 실체

- **형식적 분석은 없다.** 설계 문서 §5.4 의 S1~S7 은 말로 쓴 논증이다. 유계성(clamp), 손잡이 분리(C 와 T 가 다른 증거를 본다), dead band 폭(3배)이 걸음(1.25배)보다 크다는 것, 톱니의 진폭이 천장으로 제한된다는 것을 든다. 전제는 **도착률 λ 가 일정**하고 **라운드 지연 L(C) 가 C 에 대해 단조 비감소**라는 것이다. 플랜트 모델, 평형점, 수렴 조건, 지연(dead time) 이 있는 되먹임의 여유 분석은 없다.
- 그 논증은 1세대 법칙에 대한 것이다. PR #13 문서가 "설계 문서의 안정성 논증(S4)을 다시 해야 한다" 고 적었는데([fix-adaptive-batch-pipeline.md](SmartBFT_Pipeline/docs/pr/fix-adaptive-batch-pipeline.md)), PR #15 로 법칙을 바꾼 뒤에도 다시 쓰이지 않았다.
- **테스트는 G2 가 문제 되는 플랜트를 모델링하지 않는다.** `TestTunerNoOscillationUnderSteadyLoad` ([batchtuner_internal_test.go:732](SmartBFT/internal/bft/batchtuner_internal_test.go#L732)) 는 도착률 {100, 400, 5000}/s 의 합성 플랜트에서 마지막 200 결정 동안 파라미터가 안 바뀌는지 본다. 이 플랜트의 **라운드 지연은 C 와 무관한 상수 10 ms** 다. 지연이 배치 크기에 따라 늘지 않으니 G2 는 걸릴 수 없다. `TestTunerBounded` ([batchtuner_internal_test.go:694](SmartBFT/internal/bft/batchtuner_internal_test.go#L694)) 는 무작위 사건 10,000개에 clamp 가 지켜지는지만 본다.
- step, ramp, burst 입력에 대한 테스트나 분석은 없다.

### 실제로 진동했다 (저자 자신의 측정)

단위 테스트가 "진동 없음" 을 통과시킨 법칙이 실제 시스템에서 진동했다. [fabric-first README §8](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md) 의 진단 셀(`diag/batch100-load400-w4-adaptive-diag`, 489.5 TPS, 9.87 tx/block):

- 리더의 튜너 변경 272건 중 FULL(성장) 131건, GUARD_DOWN(G2) 125건, DRAIN 3건. 올림과 내림이 거의 같은 수다.
- C 는 처음 약 8 s 동안 25 → 99 로 자라고, G2 가 켜지는 10.5 s 시점부터 3 s 사이에 99 → 2~9 로 내려간 뒤 한 자릿수 근처에서 진동한다(시간 가중 중앙값 9).
- G2 가 걸린 순간의 74 % 에서 풀에 100건 넘게(중앙값 208) 기다리고 있었다.

이것은 지연 기반 제어의 교과서적 실패다. 큰 배치의 라운드가 긴 것은 정상인데 그것을 혼잡으로 판정했다.

### 고친 방식에 대한 평가

PR #15 는 G2 를 "backlog 가 0 일 때만" 으로 좁혔다. 대조 이미지 `g2off`(G2 를 사실상 끈 일회용 빌드, 커밋되지 않음)가 678.8 TPS 로 정적 배치와 같아진 것이 근거다([fabric-second README A5](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md)). 심사자로서의 문제 제기:

1. **고부하에서 G2 는 이제 없는 것과 같다.** backlog 가 있는 한 R1 만 작동하므로 C 는 단조 증가해 CCap(= 정적 설정)에 붙는다. 포화 구간에서 "adaptive ≡ static" 이 되는 것은 법칙의 구조상 당연한 결과다. 진동을 제어로 해결한 것이 아니라 제어를 꺼서 없앤 것이다.
2. **수정 뒤 셀에는 튜너 궤적이 없다.** `cells-fix/fix-batch100-*-adaptive*` 네 셀의 `orderer1.log.gz` 에서 "Adaptive batch" 로그는 0줄이다(직접 셌다. 이 로그는 Debug 수준이다, [batchtuner.go:557](SmartBFT/internal/bft/batchtuner.go#L557)). 수정 뒤에 C 가 어떻게 움직였는지, G2 가 몇 번 걸렸는지 보여 주는 자료가 없다. 근거는 tx/block 평균(59.0, 64.5)뿐이다. "진동이 사라졌다" 는 **직접 확인되지 않았다**.
3. **R3 와 R5 가 맞물리는 구간.** 진단 로그 첫머리에 부하가 없을 때 `TIMEOUT_LOW_FILL` 로 T 가 50 → 37.5 ms 로 내려가고 곧 `RELAX` 두 번으로 46.875 → 50 ms 로 되돌아가는 것이 찍혀 있다([tuner-orderer1.txt](SmartBFT_Pipeline/results/2026-12-03-fabric-first/diag/tuner-orderer1.txt) 3~5행). 띄엄띄엄한 부하에서 T 가 두 규칙 사이를 오갈 수 있다. 진폭은 작지만 분석된 적이 없다.
4. **backlog 0/양수 경계**(28번 결함 4)에서의 한계 순환 가능성은 다뤄지지 않았다.

깊이 제어기도 측정에서 짧게 요동했다. 느린 팔로워 셀에서 깊이가 4 → 2 → 1 → 2 → 3 → 4 로 0.7 s 안에 5번 바뀌고 끝났다([fabric-first README §5](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md)). 약한 팔로워(CPU 0.3) 셀은 한 셀에서 33번 바뀌었다. 안정성 분석은 없다.

**판정: 안정성은 분석으로도, 측정으로도 뒷받침되지 않는다.** 있는 것은 유계성(clamp)과, 지연이 상수인 합성 플랜트에서의 테스트뿐이다.

---

## 32. 비잔틴 노드가 제어 신호를 조작할 수 있는가

### (a) 느리거나 투표를 미루는 팔로워가 깊이를 낮춘다: **가능하다. 한 대로 충분하다.**

- 팔로워의 진행 정도는 그 팔로워가 보낸 prepare/commit 의 순번으로 기록된다(`recordFollowerVote` [view.go:1355-1362](SmartBFT/internal/bft/view.go#L1355)). 이 기록은 `processMsg` 에서 **창 검사, 다이제스트 검사, 서명 검사보다 먼저** 일어난다 ([view.go:427](SmartBFT/internal/bft/view.go#L427)). 내용이 유효한지와 무관하게 "순번" 만 본다.
- `lag` 는 팔로워에 대한 **최댓값**이다 ([view.go:1375-1380](SmartBFT/internal/bft/view.go#L1375)). f 대가 공모할 필요가 없다.
- 공격: 팔로워 한 대가 자기 투표를 W 순번 이상, 3W 순번 이하로 늦춰 보낸다. `lag ≥ W` 가 유지되므로 governor 는 W 결정마다 깊이를 절반으로 내려 1 에 묶는다 ([depthgovernor.go:59-61](SmartBFT/internal/bft/depthgovernor.go#L59)). 비용은 거의 없다. 투표를 늦추기만 하면 된다.
- 탐지, 블랙리스트, 뒤처진 팔로워의 수를 f 로 제한하는 규칙(예: "f+1 번째로 느린 팔로워만 본다") 은 없다.
- 피해의 한계: 유효 깊이는 1 아래로 내려가지 않는다. 즉 파이프라이닝을 끈 수준까지다. 그 차이가 얼마인지는 조건에 따른다. `MaxMessageCount 10`, RTT 50 ms 에서 정적 W=1 은 110.2 TPS, W=4 는 422.3 TPS 였다([fabric-second README A1](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md)). 이 수치는 공격을 측정한 것이 아니라 정적 깊이의 차이이고, 공격 자체의 측정은 없다(미확인).
- 정직한 느린 팔로워도 같은 효과를 낸다. 측정에서 느린 팔로워 한 대가 있을 때 adaptive depth 를 켠 셀은 420.1, 423.1 TPS, 끈 셀은 459.6 TPS 였다([fabric-first README §5](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md)). 정족수 밖의 한 대를 위해 전체를 늦춘다.
- 저자도 안다. "일부러 늦게 투표하는 팔로워 하나가 리더를 깊이 1 에 묶을 수 있다 ... 이것이 기본값이 꺼짐인 이유다"([feat-adaptive-depth.md](SmartBFT_Pipeline/docs/pr/feat-adaptive-depth.md)). **알려진 공격을 기본값으로 피하는 것은 방어가 아니다.** 켜는 순간 f = 1 의 성능 공격에 노출되는 기능을 BFT 논문의 기여로 올릴 수는 없다.
- 반대 방향: 팔로워가 아주 큰 순번의 투표를 한 번 보내면 `next` 가 뛰어 그 뒤로 계산에서 빠진다(`next >= low` 는 건너뜀). 자기 뒤처짐을 숨길 수 있다. 다른 노드에 해는 없지만, 신호가 검증되지 않는다는 증거다.
- 이 공격에 대한 테스트는 없다. `adaptive_depth_internal_test.go`, `pipeline_adaptive_depth_test.go` 는 정직하게 뒤처진 팔로워만 다룬다.

### (b) 투표를 늦춰 라운드 지연을 부풀린다: **제한적으로 가능하다.**

- G2 의 입력은 리더가 잰 제안~결정 시간이다 ([batchtuner.go:378](SmartBFT/internal/bft/batchtuner.go#L378)). 결정은 정족수가 모이면 나므로, 비잔틴 팔로워가 늦출 수 있는 한계는 "자기를 뺀 정직한 정족수가 모이는 시각" 까지다. 정직한 팔로워들의 응답 시간이 고르지 않으면(지리적으로 흩어진 배치) 평소 빠른 쪽에 있던 비잔틴 노드가 빠지는 것만으로 지연이 γ = 2배를 넘을 수 있다.
- G2 에는 K 연속 조건이 없으므로 EWMA 가 문턱을 넘으면 결정마다 C 를 0.75배씩 내린다.
- 피해의 한계: (i) PR #15 뒤로 G2 는 `Waiting() == 0` 일 때만 걸린다. 요청이 쌓이면 R1 이 되올린다. (ii) C ≥ CMin = 1. (iii) 대기 나이가 `0.5 × RequestForwardTimeout` 에 닿으면 G1 이 (CCap, TMin) 으로 올린다. 따라서 효과는 저부하에서 배치를 잘게 쪼개 라운드 수를 늘리는 정도다.
- 이 한계는 논증일 뿐이다. 공격 실험도, 적대적 테스트도 없다(미확인).
- 클라이언트도 신호를 만든다. 요청을 몰아 보내면 "가득 참 + backlog" 로 C 가 오르고, 띄엄띄엄 보내면 φ < 0.25 로 T 가 내려간다. 범위는 clamp 안이다.

### (c) 비잔틴 리더가 임의의 배치 크기를 고른다: **막지 않는다. 막으려는 설계도 아니다.**

- 튜너의 출력은 리더 프로세스 안에서 `Batcher` 의 파라미터를 바꿀 뿐이다. 제안에 실리지 않고, 팔로워는 배치 건수·바이트·타임아웃을 검사하지 않는다. 설계 문서가 이를 명시한다(§2.2: 라이브러리, 테스트 하네스, Fabric verifier 모두 건수를 검사하지 않음. §11: "적응형 배치 제어는 공격 표면을 추가하지 않는다").
- "공격 표면을 추가하지 않는다" 는 참이다. 그러나 뒤집으면 **적응형 제어는 비잔틴 리더에 대해 아무 보장도 주지 않는다**는 뜻이다. 비잔틴 리더는 튜너를 무시하고 1건짜리 배치를 타임아웃 직전마다 내보낼 수 있다. 이를 제한하는 것은 원래 SmartBFT 의 요청 타임아웃 → complain → 뷰 체인지뿐이고, 적응형 제어와 무관하다.
- 따라서 이것은 "프로토콜" 이 아니다. 프로토콜이라면 (i) 메시지나 상태에 드러나고 (ii) 다른 참여자가 준수 여부를 검사할 수 있어야 한다. 둘 다 아니다.

### 방어되지 않는 것 정리

| 항목 | 상태 |
|---|---|
| 팔로워 1대의 지연 투표로 깊이를 1 에 고정 | 방어 없음. 기본값 꺼짐으로 회피 |
| `recordFollowerVote` 가 검증 전에 기록 | 방어 없음 ([view.go:427](SmartBFT/internal/bft/view.go#L427)) |
| 지연 부풀리기로 저부하에서 C 축소 | 한계는 있으나(CMin, G1, backlog 조건) 실험 없음 |
| 비잔틴 리더의 임의 배치 | 방어 없음. 기존 뷰 체인지에 의존 |
| consenter 마다 플래그가 다른 경우 | 강제 없음. 안전성에는 영향이 없으나 리더에 따라 성능 특성이 달라진다 |
| 리더 교체 시 튜너 상태 초기화(CCap/4 에서 재시작) | 뷰 체인지를 반복 유발하는 공격자가 있으면 매번 성장 구간을 다시 거친다. 측정 없음(adaptive batch 를 켠 셀은 전부 `mode: normal` 이다) |

---

## 33. 적응형이 고정 배치/고정 파이프라인보다 낫다는 것을 어떤 실험으로 보일 수 있는가

### 지금 있는 측정이 보여 주는 것

환경: 단일 호스트(Apple M1 Pro), orderer 4대, netem, Caliper, 40 s 셀, 셀당 1~2회([fabric-first README "환경", "한계"](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md)).

**adaptive batch** (`MaxMessageCount 100`, RTT 20 ms)

| 조건 | 정적 | adaptive | 판정 | 출처 |
|---|---|---|---|---|
| W=1, backlog 400, 수정 전 | 624.9 TPS | 661.9 TPS | 1회씩. 차이 약 6 %. 같은 README 가 "같은 조건의 정적 W=4 두 셀이 약 10 % 벌어진다" 고 적는다. 저자도 "차이를 판정할 수 없다" 로 고쳤다([decisions-2026-12-04.md](SmartBFT_Pipeline/docs/notes/decisions-2026-12-04.md) 3번) | fabric-first §8 |
| W=4, backlog 400, 수정 전(1세대) | 685.3, 759.7 | 480.9 | **졌다** (8.7 tx/block) | fabric-first §8 |
| W=4, backlog 400, PR #13 뒤(2세대) | 685.3, 759.7 | 531.3, 487.0 | **졌다** (9.5, 9.0 tx/block) | fabric-first §8 |
| W=4, backlog 400, PR #15 뒤(3세대) | 713.4, 622.8 | 702.1, 696.7 | **같다**. "차이는 편차 안" | fabric-second B2 |
| W=1, backlog 400, PR #15 뒤 | 같은 이미지의 정적 셀 없음 | 689.9 | 비교 불가 | fabric-second B2 |
| W=4, 고정 50 tx/s, 수정 전 | 50.0 TPS, 평균 지연 0.09 s | 50.0 TPS, 0.06 s, 0.06 s | TPS 동일. 지연 0.03 s 차이, 정적 1회 | fabric-first §8 |
| W=4, 고정 50 tx/s, PR #15 뒤 | 같은 이미지의 정적 셀 없음 | 50.0 TPS, 0.07 s | 비교 불가 | fabric-second B2 |

저자 자신의 문장: "이 호스트의 상한(약 700 tx/s)에 양쪽 다 닿으므로 'adaptive 가 정적보다 빠르다' 는 측정은 아니다. 뒤지지 않게 된 것까지다"([fabric-second README B2](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md)).

불편한 부분을 그대로 적는다.

1. **adaptive batch 가 정적 배치를 이긴 측정은 없다.** 유일하게 앞선 셀(W=1, 661.9 대 624.9)은 1회씩이고 편차 안이다.
2. **두 세대의 법칙이 정적 배치에 졌다(480.9~531.3 대 685.3~759.7 TPS, 표의 값으로 계산하면 22~37 % 낮다).** 그 법칙이 설계 문서에 "안정성 논증" 과 함께 실려 있던 것이다.
3. **3세대가 "같다" 는 것은 포화 구간에서 제어가 사실상 꺼지기 때문이다**(31번). 적응의 증거가 아니다.
4. **저부하 지연 이득(0.09 → 0.06 s)이 유일한 긍정적 신호인데 근거가 약하다.** 정적 1회, 평균값뿐이다. `summary.json` 에는 평균·최소·최대 지연만 있고 p50/p99 가 없다. 그리고 이 이득은 T 가 TMin(12.5 ms)으로 내려간 효과일 가능성이 높은데(코드에서 유도, 로그로는 미확인), 그렇다면 **정적으로 T = 12.5 ms 를 준 설정과 같아야 한다.** 그 대조군이 없다.
5. 정적 설정의 sweep 은 이 호스트에서 `MaxMessageCount` 100 이나 500 이면 깊이와 무관하게 약 700 tx/s 상한에 닿는다는 것을 보였다([fabric-second README A1](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md)). adaptive 의 C 는 정적 값 이하이므로 이 상한을 넘을 수 없다.
6. 라이브러리 수준(Fabric 없이) adaptive batch 벤치 결과는 `results/` 에서 찾지 못했다. 설계 문서 §10 Q4 의 민감도 sweep(k ∈ {2,3,5}, γ ∈ {1.5,2,3})을 돌린 결과도 찾지 못했다(미확인).

**adaptive depth** (RTT 20 ms, W=4; [fabric-first README §5](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md))

| 조건 | 끔 | 켬 | 판정 |
|---|---|---|---|
| 느린 팔로워(+100 ms) | 459.6 TPS | 420.1, 423.1 TPS (깊이 변경 5회씩) | 낮다. 팔로워는 어느 쪽에서도 따라오지 못했다 |
| 약한 팔로워 CPU 0.3 | 462.8 TPS, orderer4 합의 블록 34 / 2593 | 479.1 TPS, 183 / 2350 (변경 33회) | "탈락을 늦출 뿐 막지 못한다". TPS 는 중복 순서화로 오염되어 비교하지 않는다고 README 가 적는다 |
| 약한 팔로워 CPU 0.6 | 574.0 TPS | 533.8 TPS (변경 18회) | "1회씩이고 반복 편차 안" |

README 의 결론: "이득을 보인 셀이 없다." 2차 측정(`fix` 이미지)에서 adaptive depth 는 다시 재지 않았다. B4 는 "계속 느린 팔로워" 가 수정 뒤에도 탈락할 수 있다고만 적는다.

### 없는 실험

- 동적 부하(step, ramp, burst, diurnal): **0건.** 모든 셀이 닫힌 고리 backlog 400 이거나 고정 속도 한 값이다.
- 최선의 정적 설정을 sweep 으로 찾아 놓고 비교한 실험: 0건. 비교 대상은 `MaxMessageCount 100`, T 50 ms 하나다.
- 꼬리 지연(p95/p99): 0건.
- 다중 호스트: 0건.
- 두 제어기를 함께 켠 실험: 0건.
- 장애·공격 아래의 adaptive batch(리더 크래시 뒤 재성장, 지연 투표 공격): 0건.
- 요청 크기가 커서 바이트 한도로 닫히는 워크로드: 0건.
- 파라미터 민감도(K, γ, α, RefWindow, CInit): 0건.
- 통계 검정: 0건. 셀당 1~2회다.

### 보여야 할 가설

적응형 제어가 정적 설정보다 **처리량이 높다**는 주장은 이 설계로는 원리적으로 불가능하다(C ≤ 정적 C). 세울 수 있는 가설은 다음뿐이다.

- **H1 (부하 범위에 대한 강건성).** 부하가 낮은 구간과 높은 구간을 오가는 워크로드에서, 어떤 **단일** 정적 (C, T) 도 지연과 처리량을 동시에 최선으로 만들지 못하는데 adaptive 는 각 구간에서 그 구간 최선의 정적 설정에 가깝다.
- **H2 (전환 비용).** 부하가 바뀐 뒤 adaptive 가 새 운전점에 닿는 시간이 짧고 그동안의 손실이 작다.
- **H3 (깊이).** 따라올 수 있는 느린 팔로워가 있을 때 adaptive depth 가 그 팔로워의 탈락(sync 로 전락)을 막고, 그 대가인 처리량 손실이 정적으로 W 를 낮춘 것보다 작다.

H1 이 성립하지 않으면 "T 를 작게, C 를 크게 정적으로 주면 된다" 로 끝난다. 실제로 SmartBFT 의 배치는 건수가 차거나 타임아웃이 되면 닫히므로 (큰 C, 짧은 T) 가 이미 부하에 적응하는 구조다. **이 자명한 대조군을 이겨야 한다.**

### 실험 설계

**환경**
- 물리적으로 분리된 4대 이상(N=4, 7). 호스트 상한이 병목이 아니어야 한다. 지금의 약 700 tx/s 상한 아래에서는 어떤 차이도 가려진다.
- RTT ∈ {0, 20, 100} ms, W ∈ {1, 4, 8}.
- **열린 고리** 부하 발생기. 닫힌 고리는 시스템이 느려지면 부하도 줄어 지연 악화를 숨긴다. 지연은 의도한 송신 시각 기준으로 잰다.

**워크로드**
| 이름 | 꼴 | 겨냥하는 것 |
|---|---|---|
| step | 50 → 무릎의 90 % → 50 tx/s, 각 60 s | 수렴 시간, 오버슈트, R5 복귀 |
| ramp | 0 → 무릎의 120 % 를 120 s 에 걸쳐 선형 | 문턱 근처의 떨림, backlog 0/양수 경계 |
| burst | 평균 무릎의 30 %, 1 s 동안 10배 burst 를 10 s 마다 | G1, G2, 천장 기억 |
| diurnal | 10분 주기 사인파(무릎의 10~90 %) | 느린 변화 추종 |
| 정상(저/중/고) | 무릎의 10 %, 50 %, 90 %, 110 % | 정적 설정과의 정상 상태 비교 |
| 큰 요청 | 요청 크기를 키워 바이트 한도로 닫히게 | 28번 결함 1 |
| 혼합 크기 | 작은 요청과 큰 요청의 혼합 | 충만율 신호의 타당성 |

**비교군**
1. 정적 격자: C ∈ {10, 25, 50, 100, 250, 500} × T ∈ {12.5, 25, 50, 100, 200} ms × W. 여기서
   - 워크로드별 최선(사후에 고른 oracle static),
   - 모든 워크로드에 걸쳐 최선인 단일 설정,
   - 자명한 대조군 (C = CCap, T = TMin).
2. adaptive (기본 파라미터).
3. 절제(ablation): G2 끔, R2/R3 끔(C 만), R1/G2 끔(T 만), 천장 기억 끔, 세대 규칙 끔.
4. 민감도: K ∈ {2, 3, 5}, γ ∈ {1.5, 2, 3}, α ∈ {0.1, 0.3, 0.5}, CInit ∈ {CCap/4, CCap}.
5. 깊이: 정적 W ∈ {1, 2, 4} 대 adaptive depth, 그리고 batch 와 depth 를 함께 켠 조합.
6. 다른 정책: 설계 문서가 기각한 목표 지연 PID 와 Little's law 크기 계산을 최소한 하나는 구현해 비교한다. 기각 사유가 측정으로 뒷받침되어야 한다.

**지표**
- 처리량, 종단 지연 p50/p95/p99(구간별로 따로).
- 시계열: C(t), T(t), 유효 깊이(t), tx/block, `Waiting()`, guard trip 수. 지금 수정 뒤 셀에는 이 궤적이 없다. Debug 로그에 의존하지 말고 메트릭을 수집해야 한다(배치 쪽 메트릭은 이미 있다: [metrics.go:348-365](SmartBFT/pkg/api/metrics.go#L348). 깊이 쪽은 없다).
- 제어 품질: step 뒤 새 정상 상태의 ±10 % 에 드는 시간, 오버슈트, 분당 파라미터 변경 수(진동 지수), 방향 전환 수.
- 부작용: 요청 forward 수, complain 수, 뷰 체인지 수, 팔로워 뒤처짐, sync 수, 중복 순서화 수.
- 워밍업을 뺀 값과 포함한 값을 둘 다 보고한다. 설계 문서 §10 Q3 는 "벤치는 warm-up 구간을 제외" 라고 적는데, CInit = CCap/4 에서의 성장 구간은 adaptive 의 비용이므로 빼면 안 된다. 리더 교체마다 다시 치르는 비용이다.

**반복과 통계**
- 저자의 측정에서 같은 조건의 반복 편차가 최대 27 % 다([fabric-second README A1](SmartBFT_Pipeline/results/2026-12-04-fabric-second/README.md)). 변동계수를 10 % 로 가정해도 10 % 차이를 유의수준 0.05, 검정력 0.8 로 검출하려면 군당 약 16회가 필요하다(표준 두 표본 공식 n ≈ 2(1.96+0.84)²σ²/δ² 에 의한 계산이며 측정값이 아니다). 편차가 더 크면 더 많이 필요하다. 다중 호스트에서 편차를 먼저 재고 반복 수를 정해야 한다.
- 셀 순서를 무작위로 섞고 설정을 번갈아 실행한다(시간에 따른 호스트 상태 변화 제거).
- 평균과 95 % 신뢰구간(bootstrap), 두 군 비교는 Welch t 또는 Mann-Whitney, 효과 크기, 다중 비교 보정(Holm).
- 판정 기준을 미리 적는다. 예: "adaptive 가 모든 구간에서 구간별 oracle static 의 처리량 95 % 이상, p99 지연 110 % 이하이고, 단일 최선 정적 설정은 적어도 한 구간에서 이 기준을 벗어난다."

**적대적 조건**
- 팔로워 1대가 투표를 W~3W 순번 늦춘다(32a). 유효 깊이 궤적과 처리량.
- 팔로워 1대가 빠른 응답과 느린 응답을 오간다(32b). G2 trip 수와 C 궤적.
- adaptive batch 를 켠 채 리더 크래시. 복구 뒤 처리량이 정적 수준으로 돌아오는 시간.
- 리더 로테이션을 켠 W=1 에서 adaptive batch(28번 결함 3 의 확인).

---

## 심사자 관점의 지적

### 1. 제목의 "adaptive batching protocol" 은 현재 증거로 지지되지 않는다

세 단어가 각각 문제다.

- **protocol**: 리더 프로세스 안의 파라미터 조절기다. 메시지 형식, 팔로워의 검증, 합의된 상태가 없다(32c). 비잔틴 리더는 이를 무시할 수 있고 누구도 알 수 없다. BFT 논문에서 "protocol" 은 결함 모델 아래의 보장을 함의한다. 그런 보장이 없다.
- **adaptive**: 포화 구간에서는 C 가 정적 상한에 붙어 정적 설정과 같아지고(31번), 저부하에서의 이득은 평균 지연 0.03 s, 정적 1회가 전부다(33번). 부하가 **변하는** 조건에서 재 본 적이 한 번도 없다. 적응을 보이려면 변하는 입력이 있어야 한다.
- **batching**: 조절 범위가 정적 설정의 아래쪽뿐이다. 바이트 한도는 건드리지 않고, 바이트로 닫히는 배치는 오분류한다(28번).

그리고 기본값이 꺼짐이다. 저자의 현재 권고는 "깊이 2 이상에서 포화 부하이면 켜지 않는다"(fabric-first §8, 수정 전)에서 "뒤지지 않게 됐다"(fabric-second B2)로 옮겨 왔을 뿐이다. **기본으로 꺼 두고 "지지 않는다" 까지만 주장하는 기능을 제목에 올릴 수 없다.**

제목을 유지하려면 최소한 다음을 보여야 한다.
1. H1 을 동적 워크로드에서, 자명한 대조군 (C = CCap, T = TMin) 과 워크로드별 oracle static 에 대해, 다중 호스트에서, 군당 10회 이상과 신뢰구간으로.
2. 3세대 법칙에 대한 안정성 논증(최소한 backlog 0/양수 경계와 지연이 C 에 비례하는 플랜트에서의 한계 순환 분석)과 그 플랜트를 쓰는 테스트.
3. 수정 뒤의 C(t), T(t) 궤적. "진동이 사라졌다" 의 직접 증거.
4. 민감도 분석. γ = 2, K = 3, RefWindow = 100 이 이 한 호스트에 맞춘 값이 아니라는 것.
5. 32번의 적대적 조건에서의 피해 한계 측정.
6. 기존 BFT 적응형 배치 기법과의 차이.

이것이 안 되면 제목에서 빼고 "선택적 배치 파라미터 조절(실험적, 기본 꺼짐)" 으로 본문 한 절이나 future work 로 내려야 한다. 깊이 쪽은 저자가 이미 "독립 기여가 아니라 운영 안전장치" 로 내렸다([decisions-2026-12-03.md](SmartBFT_Pipeline/docs/notes/decisions-2026-12-03.md)). 배치 쪽도 같은 판단이 맞다.

### 2. 제어 법칙이 한 셀을 보고 사후에 고쳐졌고, 고친 뒤의 검증이 두 셀이다

G2 는 설계 리뷰에서 "LAN 에서 정상 배치 성장을 혼잡으로 오인 가능" 이라고 경고됐고([feat-adaptive-batch.md](SmartBFT_Pipeline/docs/pr/feat-adaptive-batch.md) 130행), 실제로 그렇게 됐다. 수정(PR #15)은 진단 셀 하나와 `g2off` 대조 셀 하나(커밋되지 않은 일회용 이미지, 재현 불가)를 근거로 했고, 검증은 adaptive 2회 대 정적 2회다. 정적 두 셀이 713.4 와 622.8 로 90.6 TPS(약 13 %) 벌어지는 조건에서 2회씩의 비교는 "같다" 도 "다르다" 도 말할 수 없다. 측정 환경 하나에 법칙을 맞춘 것(overfitting)이 아니라는 증거가 없다.

### 3. 안정성 주장과 실제가 어긋났다. 테스트가 잘못된 플랜트를 쓴다

"진동 없음" 테스트는 라운드 지연이 상수인 플랜트를 쓴다. 지연 가드를 가진 제어기를 지연이 변하지 않는 모델로 검증한 것이다. 실제 시스템에서는 올림 131회 대 내림 125회로 진동했다. 설계 문서의 S1~S7 은 수정된 법칙에 맞게 다시 쓰이지 않았고, 저자의 문서가 "다시 해야 한다" 고 적어 둔 채다. 논문에 "안정성 논증" 을 실으려면 지금 것은 쓸 수 없다.

### 4. 적응형 깊이는 이득이 없고 f = 1 의 성능 공격을 연다

측정에서 이득을 보인 셀이 없다(저자 결론). 정족수 밖의 느린 한 대를 위해 전체를 늦추는 설계이고, 그 한 대는 결국 탈락했다. 팔로워의 진행 신호는 검증 전에 기록되고 최댓값으로 집계되므로 한 대가 깊이를 1 에 묶을 수 있다. 방어는 "기본값 꺼짐" 이다. 논문에 넣는다면 한계 절에 넣어야 한다. 기여 목록에 넣으면 이 공격을 지적받는다.

### 5. 두 제어기의 상호작용이 다뤄지지 않았다

깊이와 배치 크기는 같은 용량을 나눠 쓴다(W=4 에서 블록이 절반 크기가 되는 저자의 측정). 그런데 제어기는 서로 모르고, CCap 은 유효 깊이가 아니라 설정 깊이로 계산되며, 함께 켠 측정과 테스트가 0건이다. "파이프라이닝과 적응형 배치" 를 한 논문으로 묶는 이유가 바로 이 상호작용일 텐데 비어 있다. 솔직한 서술은 "두 기능은 독립이고 함께 평가하지 않았다" 다.

### 6. 라이브러리 기본 설정에서 기능이 사실상 죽는다 (코드에서 유도, 실행 미확인)

`LeaderRotation: true`, `DecisionsPerLeader: 3` 에서 K = 3 은 한 임기에 닿을 수 없다. `AdaptiveBatch` 를 켜면 C 가 CCap/4 에 고정된다. 즉 켜면 정적 설정보다 **나빠진다**. 설계 문서도 테스트도 이 조합을 다루지 않는다. Fabric 에서는 로테이션이 꺼져 있어 드러나지 않았을 뿐이다. 라이브러리 수준의 기여를 주장한다면 고치거나 `Validate` 에서 막아야 한다. 실행으로 확인되면 설계 검토가 얕았다는 증거가 된다.

### 7. 신호 분류의 결함: 바이트로 닫힌 배치

큰 요청 워크로드에서 R1 은 발동하지 않고 R3 가 T 를 줄인다(28번). Fabric 의 실제 트랜잭션은 endorsement 와 read/write set 을 실어 수 KB 가 될 수 있고 `AbsoluteMaxBytes` 가 `RequestBatchMaxBytes` 로 들어온다([util.go:460-461](wt-fabric-pipeline/orderer/consensus/smartbft/util.go#L460)). 측정 워크로드가 이 경로를 밟았는지는 미확인이다. 테스트는 밟지 않는다.

### 8. 관측 가능성과 문서의 정합성

- 수정 뒤 adaptive 셀 네 개에 튜너 로그가 없다. 결과를 해석할 자료가 tx/block 평균뿐이다.
- 깊이 제어기에는 메트릭이 없다.
- `config.go` 의 주석은 두 기능을 "not implemented yet" 이라고 적는다.
- 문서는 MIMD 를 AIMD 라고 부른다.
- 튜너 파라미터는 Fabric 에서 바꿀 수 없어, 민감도 실험을 하려면 이미지를 다시 빌드해야 한다. `g2off` 가 일회용 이미지였던 이유다.

하나하나는 작지만, 합치면 "이 기능은 마지막까지 실험 중이었다" 는 인상을 준다. 그 인상은 사실과 맞다.

---

## 미확인 항목

| 항목 | 이유 |
|---|---|
| 리더 로테이션 + `AdaptiveBatch` 에서 C 가 CInit 에 고정되는지 | 코드에서 유도. 테스트를 돌리지 않았다 |
| 바이트 한도로 닫힌 배치가 실제 Fabric 워크로드에서 발생하는지 | 측정 워크로드의 요청 크기와 배치 종료 사유를 확인하지 않았다 |
| 수정 뒤(`fix` 이미지) 셀에서의 C, T 궤적과 G2 trip 수 | 로그에 없다(Debug 수준). 메트릭 수집 여부도 확인하지 못했다 |
| 저부하 지연 이득이 T 축소 때문인지 | 코드에서의 추정. 해당 셀의 튜너 로그를 확인하지 않았다 |
| 설계 §10 Q4 의 민감도 sweep 을 돌렸는지 | `results/` 에서 결과를 찾지 못했다 |
| 라이브러리 수준 adaptive batch 벤치 | `results/` 의 Fabric 이전 벤치 README 에서 adaptive batch 수치를 찾지 못했다 |
| 32a, 32b 공격의 실제 효과 크기 | 실험도 적대적 테스트도 없다 |
| backlog 0/양수 경계에서의 한계 순환 | 분석도 측정도 없다 |
| 기존 BFT 적응형 배치 연구와의 차이 | 이 문서의 범위 밖. 저장소 안에서 대조 문서를 찾지 못했다 |
| assembler 가 배치에서 요청을 빼는 경우의 빈도 | Fabric assembler 의 동작을 확인하지 않았다 |
