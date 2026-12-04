# 01. 구현 현황 검토 (질문 1–6)

- 검토일: 2026-12-04. 검토 방식: 읽기 전용(`git log/diff/show`, `grep`, `sed`, `cat`). **빌드·테스트·린트·벤치는 실행하지 않았다.** 따라서 이 문서의 "테스트가 있다"는 "테스트 함수가 코드에 존재한다"는 뜻이고, "통과한다"는 `docs/progress.md` 의 자기 기록을 인용한 것이지 내가 확인한 것이 아니다.
- 기준 커밋: `SmartBFT` main `69c93043` (2026-12-04, PR #16 병합), `baseline` 태그 `32a628d6`, Fabric 포크 `wt-fabric-pipeline` `523f5eee5b`. 줄 번호는 별도 표기가 없으면 `SmartBFT` main `69c93043` 기준이다. baseline 줄 번호는 `wt-baseline`(`32a628d6`) 기준이다.
- 파일 링크는 `/Users/liam/Desktop/smartbft` 기준 상대 경로다.
- "테스트 통과"와 "안전성 증명"은 구분한다. 이 저장소에는 정형 명세·모델 체킹 산출물(TLA+ 등)이 없다(`SmartBFT_Pipeline` 전체에서 `.tla`, "model check", "정형 검증" 검색 결과 0건). 안전성 근거는 코드 주석·설계 문서의 논증과 시나리오 테스트뿐이다.

---

## 1. 기반이 된 원본 SmartBFT 버전

| 항목 | 값 | 근거 |
|---|---|---|
| 기반 커밋 | `32a628d6c4e1e6a3844728f33b982defce558ea5` (태그 `baseline`) | `git -C SmartBFT rev-parse baseline`, `git -C SmartBFT merge-base main upstream/main` 이 같은 값 |
| 커밋 날짜·내용 | 2026-11-01 14:03:56 +0300, "bft: enqueue a decision when its view is aborted (#742)" | `git -C SmartBFT show -s baseline` |
| 릴리스 태그와의 관계 | `v1.0.2`(`a6719ef9`, 2026-09-28) + 34 커밋. `v1.0.3`(`b93f4234`, 2026-11-09)은 baseline **뒤** 9번째 커밋이다. 즉 기반은 어떤 릴리스 태그와도 일치하지 않는 upstream main 의 중간 스냅샷이다 | `git describe`, `git rev-list --count` |
| upstream 과의 관계 | `baseline` 은 `hyperledger-labs/SmartBFT` main 의 조상. 포크 main 은 baseline 위 52 커밋(first-parent 기준 PR 병합 16건 + 템플릿 커밋 1건) | `git -C SmartBFT log --first-parent baseline..main` |
| upstream 현재 | `fb0b9446` (2026-12-03, #811). baseline 보다 33 커밋 앞, 0 뒤 | `git rev-list --left-right --count baseline...upstream/main` |
| 미병합 동기화 | 브랜치 `sync/upstream-fb0b9446` (`wt-sync-upstream`, head `4c8009aa`, draft PR #17). **main 에 병합되지 않았다.** 문서 스스로 통합 스위트 4회 중 1회 실패·원인 미확정이라고 적는다 | [progress.md:84](SmartBFT_Pipeline/docs/progress.md#L84), [sync-upstream-fb0b9446.md:3](SmartBFT_Pipeline/docs/pr/sync-upstream-fb0b9446.md#L3) |
| Fabric 쪽 의존 | `go.mod` 는 `github.com/hyperledger/SmartBFT v1.0.2` 를 요구하고 `replace` 로 `s-xoxo/SmartBFT v1.0.3-0.20261204061342-69c9304357a1` 을 건다. 의사 버전 접두사가 `v1.0.3` 이지만 포크에는 upstream `v1.0.3` 커밋(#757 프로토콜 버전 필드)이 **들어 있지 않다** | `wt-fabric-pipeline/go.mod` L17, L118 |

비판적으로 봐야 할 점:

- **평가 대상 baseline 이 이미 낡았다.** upstream 은 baseline 뒤 33 커밋에서 뷰 체인지가 넘겨주는 제안(carried proposal)의 처리, WAL 복원, 상태 전송을 다시 설계했고(#744–#753, #763–#773, #782–#811), 프로토콜 버전 필드(`Message.version = 11`)를 추가했다(`git -C SmartBFT diff baseline..upstream/main -- smartbftprotos/messages.proto`). 포크가 다시 쓴 영역(`view.go`, `viewchanger.go`, `state.go`)이 upstream 이 다시 쓴 영역과 정확히 겹친다. 논문이 "원본 SmartBFT 대비"라고 쓸 때의 원본은 2026-11-01 스냅샷이지 현재 upstream 이 아니다.
- 포크가 "편차"로 직접 고친 baseline 결함(편차 4·5번, 아래 5절)은 upstream 도 그 뒤에 고쳤다(#753 "Do not restore a proposal that a sync already delivered", #748 "restore in-flight proposal kept by a view record"). 문서는 편차 5번이 #748 과 같은 동작이라고 주장하지만 비교 테스트가 없어 **미확인**이다.
- upstream 은 #761(`e1965fed`)부터 프로토콜 버전 2 만 받는다. 포크 main 에는 버전 필드가 없으므로 **포크 노드는 현재 upstream 노드와 한 클러스터를 이룰 수 없다**(5.2절).

---

## 2. 원본 대비 변경된 파일과 핵심 함수

`git -C SmartBFT diff --shortstat baseline..main`: **58 files changed, 11451 insertions(+), 824 deletions(-)**.
`--numstat` 으로 나누면 프로덕션 19개 파일 +3429/−653(그중 생성 코드 `messages.pb.go` +144/−73), 테스트·모의 객체·테스트 데이터·PR 템플릿 39개 파일 +8022/−171. SmartBFT 포크에는 vendor 변경이 없다(Fabric 포크에는 vendor 된 SmartBFT 가 26개 파일 바뀐다).

### 2.1 프로덕션 코드

| 파일 | +/− | 무엇이 바뀌었나 | 핵심 함수 (main 줄 번호) |
|---|---|---|---|
| [internal/bft/view.go](SmartBFT/internal/bft/view.go) | +758/−254 | 단일 `Phase` 상태기계를 순번별 슬롯(`slots map[uint64]*seqState`)으로 교체. 낮은 워터마크 `ProposalSequence`, 리더 `head`. 블로킹 `processPrepares/processCommits` 를 논블로킹 `stepPrepares/stepCommits` 로 교체 | `processMsg` L396, `run` L470, `doPhase` L504, `pullBacklog` L523, `stepWindow` L555, `isBarrier` L596, `storePrePrepare` L641, `resendPrePrepares` L688, `processProposal` L778, `stepPrepares` L852, `stepCommits` L931, `applicationVerify` L972, `tryDeliver` L1304, `advanceLow` L1327, `FollowerLag` L1385, `GetMetadata` L1403, `Propose` L1462 |
| [internal/bft/controller.go](SmartBFT/internal/bft/controller.go) | +329/−68 | 리더 토큰을 용량 W 세마포어(`chan Proposer`)로. 제안을 `run()` 밖 전용 고루틴으로 분리. 요청 예약, 배리어 토큰 보류, 깊이 조절, 배치 튜너 훅 | `ProcessMessages` L361, `startView` L420, `changeView` L466, `proposerLoop` L550, `propose` L564, `assemble` L606, `decide` L654, `acquireLeaderTokens` L936, `governTokens` L951, `parkBehindBarrier` L994, `releaseBarrier` L1006, `Start` L1058, `Decide` L1146 |
| [internal/bft/state.go](SmartBFT/internal/bft/state.go) | +339/−101 | `Restore` 전면 재작성: 마지막 경계 뒤 레코드를 순번별로 접고(`foldSlots`) 체크포인트로 걸러낸다(`filterInFlight`). 뷰 체인지 레코드가 마지막일 때 in-flight 복원 | `Save` L53, `Restore` L198, `restoreInFlightBeforeViewChange` L275, `validateRestored` L314, `unmarshalAfterBoundary` L349, `foldSlots` L375, `filterInFlight` L417, `checkpointSequence` L480 |
| [internal/bft/viewchanger.go](SmartBFT/internal/bft/viewchanger.go) | +233/−91 | `ViewData` 에 in-flight 목록 송신, 수신 검증, 접두사 판정, 접두사 순차 커밋 | `depth` L471, `prepareViewDataMsg` L478, `getInFlightEntries` L558, `ValidateInFlightEntries` L823, `CheckInFlight` L943(래퍼), `CheckInFlightPrefix` L993, `processNewViewMsg` L1293, `commitInFlightProposal` L1386 |
| [internal/bft/util.go](SmartBFT/internal/bft/util.go) | +211/−21 | `InFlightData` 를 순번 맵으로. 창 상수 | `StoreProposalAt` L269, `StorePrepares` L286, `inFlightEntries` L319, `clearAbove` L335, `clearUpTo` L358, `pruneDelivered` L374, `storedWindows=4` L744, `acceptDepth` L749, `keptWindows=16` L760, `catchUpDepth` L765, `followerLagLimit` L775 |
| [internal/bft/requestpool.go](SmartBFT/internal/bft/requestpool.go) | +126/−14 | 요청 예약(`reserved`), 락 없는 크기 조회, 처리된 요청 기억 시간 | `Size` L318, `Waiting` L328, `NextRequests` L352, `Reserve` L454, `UnreserveAll` L475 |
| [internal/bft/backlog.go](SmartBFT/internal/bft/backlog.go) | +152 (신규) | 뷰 밖에서 16W 순번의 메시지를 보관(검증하지 않고 보관) | `NewMessageBacklog` L45, `Add` L53, `Messages` L99, `Advance` L125 |
| [internal/bft/batchtuner.go](SmartBFT/internal/bft/batchtuner.go) | +581 (신규) | 적응형 배치 제어 법칙 | `TunerConfigFromConfiguration` L92, `OnBatch` L325, `OnIdle` L344, `OnDecision` L370, `Reset` L469, `apply` L536 |
| [internal/bft/batcher.go](SmartBFT/internal/bft/batcher.go) | +84/−14 | 배치 파라미터를 `atomic.Pointer` 뒤로, 배치 사유 카운터 | `NextBatch` L58, `SetBatchParams` L93, `BatchParams` L108 |
| [internal/bft/depthgovernor.go](SmartBFT/internal/bft/depthgovernor.go) | +68 (신규) | 팔로워 뒤처짐 기반 깊이 조절 | `OnDecision` L52 |
| [internal/bft/heartbeatmonitor.go](SmartBFT/internal/bft/heartbeatmonitor.go) | +8/−2 | sync 임계를 `catchUpDepth(W)` 로 | `handleHeartBeat` L239–240 |
| [pkg/consensus/consensus.go](SmartBFT/pkg/consensus/consensus.go) | +69/−11 | 배선: `PipelineBarrier`, `BatchTunerConfig`, `processedMemory`, `prePrepareResendInterval`, 각 컴포넌트에 깊이 전달 | L47, `processedMemory` L346–351, `proposalMaker` L374–378, `createComponents` L448, L475–477, L494, `continueCreateComponents` L509, L513 |
| [pkg/types/config.go](SmartBFT/pkg/types/config.go) | +37 | `PipelineDepthMax`, `AdaptiveBatch`, `AdaptiveDepth`, 검증 | 필드 L87–100, 기본값 L128–130, `EffectivePipelineDepth` L135, `Validate` L216–224 |
| [pkg/api/dependencies.go](SmartBFT/pkg/api/dependencies.go) | +34 | 선택 인터페이스 3개 | `PipelineBarrier` L81, `PipelineAssembler` L96, `PipelineVerifier` L105 |
| [pkg/api/metrics.go](SmartBFT/pkg/api/metrics.go) | +219 | 메트릭 추가: `wal_records_since_boundary`, `pool_size_bytes_of_elements`, `batcher_*` 5종, `view_in_flight_proposals` | — |
| [pkg/wal/writeaheadlog.go](SmartBFT/pkg/wal/writeaheadlog.go), [metrics.go](SmartBFT/pkg/wal/metrics.go) | +27/−4 | **메트릭만** (`wal_latency_append`). 기록·fsync 경로 불변 | `Append` L410–428 |
| [smartbftprotos/messages.proto](SmartBFT/smartbftprotos/messages.proto) | +10 | `InFlightEntry` 메시지, `ViewData.in_flight = 6` | L66, L80 |
| smartbftprotos/messages.pb.go | +144/−73 | 생성 코드 | — |

### 2.2 테스트·모의 객체·기타 (39개 파일, +8022/−171)

- 신규 단위 테스트(`internal/bft`): `view_window_internal_test.go`(967), `batchtuner_internal_test.go`(786), `controller_window_internal_test.go`(527), `state_window_test.go`(410), `viewchanger_window_test.go`(364), `adaptive_depth_internal_test.go`(242), `prev_proposal_internal_test.go`(241), `view_barrier_internal_test.go`(170), `backlog_internal_test.go`(145), `controller_barrier_internal_test.go`(145), `requestpool_internal_test.go`(112), `view_metrics_internal_test.go`(112), `metrics_recorder_test.go`(99).
- 기존 단위 테스트 수정: `controller_test.go`(507±), `batcher_test.go`(230±), `requestpool_test.go`(222±), `util_test.go`(97±), `heartbeatmonitor_test.go`(37±), `state_test.go`(13±), `controller_decide_test.go`(3±), `pkg/types/config_test.go`(96), `pkg/wal/metrics_test.go`(74).
- 신규 통합 테스트(`test/`): `pipeline_window_test.go`(604), `message_histogram_test.go`(350) + `testdata/message_histogram_baseline.json`(113), `pipeline_viewchange_test.go`(333), `adaptive_batch_test.go`(282), `pipeline_chained_test.go`(150), `pipeline_rejoin_test.go`(108), `pipeline_config_test.go`(94), `pipeline_adaptive_depth_test.go`(82), `pipeline_barrier_test.go`(68), `pipeline_assembler_test.go`(47). 하네스 수정: `test_app.go`(169±), `reconfig.go`, `wal_truncation_test.go`.
- 모의 객체: `internal/bft/mocks/batcher.go`(85), `mocks/request_pool.go`(73). 기타: `.github/PULL_REQUEST_TEMPLATE.md`.

### 2.3 Fabric 포크 (`wt-fabric-pipeline`, `98dc3b24..523f5eee5b`, vendor 제외)

12개 파일 +468/−13. 프로덕션: [pipeline.go](wt-fabric-pipeline/orderer/consensus/smartbft/pipeline.go)(신규 68줄, `PipelineConfig.Apply` L49), [assembler.go](wt-fabric-pipeline/orderer/consensus/smartbft/assembler.go)(`AssembleProposalAfter` L50, `headerAndLastConfigOf` L104), [verifier.go](wt-fabric-pipeline/orderer/consensus/smartbft/verifier.go)(`VerifyProposalAfter` L112, `IsBarrier` L133), `chain.go`(배선 6줄), [consenter.go](wt-fabric-pipeline/orderer/consensus/smartbft/consenter.go)(yaml 디코드 L104, `Apply` L202), `util.go`(5줄), `sampleconfig/orderer.yaml`(+20), `go.mod`(replace). 테스트: `pipeline_test.go`(211), `chain_test.go`(+58), `util_network_test.go`(+9).

---

## 3. feat 1–10 과 fix PR 상태

번호는 `docs/progress.md` 의 순번이다. **`docs/notes/00-summary.md` 의 번호는 다르다**(00-summary 는 7=adaptive-depth, 8=config-barrier, 9=api-prev-proposal, 10=fabric `feat/smartbft-pipeline-verifier`; [00-summary.md:63–66](SmartBFT_Pipeline/docs/notes/00-summary.md#L63)). 두 문서가 같은 "feat N"으로 다른 기능을 가리키므로 논문·발표에서 번호를 그대로 인용하면 안 된다.

### 3.1 feat

| # | 브랜치 / PR / 병합 커밋 | 상태 | 코드 위치 | 덮는 테스트 | 알려진 한계 |
|---|---|---|---|---|---|
| 1 | `feat/metrics-round-latency` / #2 / `fa0ae1ad` | **구현 완료** | 순번별 `prePrepareBegin`([view.go:757](SmartBFT/internal/bft/view.go#L757), L767), `view_in_flight_proposals`, `wal_latency_append`([writeaheadlog.go:410](SmartBFT/pkg/wal/writeaheadlog.go#L410)) | `TestViewPrePrepareLatencyPerSequence`, `TestWriteAheadLogFile_AppendObservesLatency`, `metrics_recorder_test.go` | 플래그 없이 항상 켜짐. 관측만 추가 |
| 2 | `feat/pipeline-config` / #1 / `d9d36397` | **구현 완료** | [config.go:87–100](SmartBFT/pkg/types/config.go#L87), `Validate` L216–224 | `TestConfigurationValidatePipelineDepth`, `TestConfigurationEffectivePipelineDepth`, `TestPipelineConfigSurvivesRestart`, `TestReconfigCarriesPipelineFields` | 절대 상한 없음. `AdaptiveBatch`/`AdaptiveDepth` 는 검증 대상이 아님. **필드 주석이 지금도 "not implemented yet"**(L90–91, L94) |
| 3 | `feat/adaptive-batch` / #3 / `5ae45b7c` (+fix #13, #15) | **구현 완료** | [batchtuner.go](SmartBFT/internal/bft/batchtuner.go), [batcher.go:93](SmartBFT/internal/bft/batcher.go#L93), 훅 [controller.go:573–588](SmartBFT/internal/bft/controller.go#L573), L717 | `batchtuner_internal_test.go` 의 `TestTuner*` 23개, `TestSetBatchParams*`, `TestLeaderProposeDrivesBatchTuner`, 통합 `TestAdaptiveBatchGrowsUnderLoad`, `…Pipelined`, `…RelaxesWhenIdle`, `…OffIsBaseline` | 병합 뒤 제어 법칙이 두 번 고쳐졌다(#13: 결정을 순번으로 매칭, #15: 가드 G2). 팔로워는 배치 크기를 검사하지 않는다([feat-adaptive-batch.md:66](SmartBFT_Pipeline/docs/pr/feat-adaptive-batch.md#L66)). 효과 평가는 다른 검토 문서의 범위 |
| 4 | `feat/pipeline-window` / #4 / `323db6b2` (+fix #5, #8, #9, #14, #16) | **구현 완료** (범위: 리더 순환 OFF 한정) | 슬롯·창: [view.go:555](SmartBFT/internal/bft/view.go#L555); 토큰: [controller.go:550](SmartBFT/internal/bft/controller.go#L550), L936; 예약: [requestpool.go:454](SmartBFT/internal/bft/requestpool.go#L454) | 단위 `TestViewSlotRouting`, `TestViewInOrderDeliver`, `TestViewFollowerPreparePrecondition`, `TestViewKeepsPrePreparesAboveWindow`, `TestViewLeaderResendsPrePrepares`, `TestControllerTokenSemaphore`, `TestProposerLoopProposesForEveryToken`, `TestReqPoolReserve`; 통합 `TestMultiInFlightBasic`(W=4), `TestPipelineDecideInOrder`(W=3), `TestPipelineLeaderStopsAtWindow`(W=3), `TestPipelineFollowerBehindKeepsUp`(W=4) | `LeaderRotation=true`(라이브러리 기본값, [config.go:124](SmartBFT/pkg/types/config.go#L124))와 함께 쓸 수 없다([config.go:217](SmartBFT/pkg/types/config.go#L217)). 블랙리스트 경로도 따라서 W>1 에서 쓰이지 않는다. pre-prepare 재전송은 하트비트 주기([consensus.go:384](SmartBFT/pkg/consensus/consensus.go#L384) 부근 `prePrepareResendInterval`)라 라운드보다 훨씬 길다. `Decide` 가 뷰 고루틴을 막는다(4·6절). 병합 뒤 fix 5건이 이 기능을 고쳤다 |
| 5 | `feat/state-wal-window` / #6 / `aab360af` | **구현 완료** (설계에서 축소) | [state.go:198–475](SmartBFT/internal/bft/state.go#L198), 절단 규칙 [view.go:820](SmartBFT/internal/bft/view.go#L820) | `TestRestoreFoldsWindow`, `TestRestoreErrors`, `TestRestoreDepthOneMatchesBaseline`, `TestSaveCountsRecordsSinceBoundary`, `TestViewTruncatesAtLowestOpenSequence`, `TestViewStartsFromRestoredSlots`, 통합 `TestPipelineRestartRestoresInFlight`, `TestPipelineLeaderRestartWithInFlight`, `TestPipelineRestartAfterDeliveryStartsClean` | 계획한 `WindowMark` 레코드는 채택하지 않았다([design-state-wal-window.md:13](SmartBFT_Pipeline/docs/notes/design-state-wal-window.md#L13)). WAL 그룹 커밋·압축 없음. 재시작 사이에 `PipelineDepthMax` 를 낮추면 in-flight 가 있을 때 기동이 **오류로 실패**한다([state.go:427–431](SmartBFT/internal/bft/state.go#L427)) |
| 6 | `feat/viewchange-multi-inflight` / #7 / `e845b957` | **구현 완료** (안전성은 논증 수준, 증명 아님) | [viewchanger.go:478–595](SmartBFT/internal/bft/viewchanger.go#L478), L823, L993, L1318–1336; proto [messages.proto:66–80](SmartBFT/smartbftprotos/messages.proto#L66); D1 [controller.go:492](SmartBFT/internal/bft/controller.go#L492) | `TestCheckInFlightPrefix`, `TestValidateInFlightEntries`, `TestPrepareViewDataMultiInFlight`, `TestInFlightDataClearAboveAndEntries`, `TestInFlightClearedAfterSyncAndViewChange`, `TestRestoreAfterViewChangeRecordKeepsPrefixInFlight`, `TestRestoreRejectsMismatchedCommit`, 통합 `TestMultiInFlightThenViewChange`, `TestMultiInFlightThenLeaderDisconnect`, `TestRepeatedLeaderChangesKeepDecisions`, `TestLaggingLeaderSyncsThenViewChanges`, `TestPipelineRestartThenViewChangeCarriesRestored`, `TestRestartDuringViewChangeReportsPrefix` (전부 W=3) | 접두사는 새 뷰에서 **한 건씩 직렬로** 커밋된다(6절). `ViewData` 가 제안 본문을 W 건까지 싣는다(메시지 크기 ∝ W × 블록). 깊이가 다른 노드가 섞이면 뷰 체인지가 거부된다(5절). 통합 테스트는 유실·단절만 다루고 비잔틴 리더는 없다 |
| 7 | `feat/config-barrier` / #10 / `fdfc1d56` | **구현 완료** | [view.go:566](SmartBFT/internal/bft/view.go#L566), L588, L596; [controller.go:977–1026](SmartBFT/internal/bft/controller.go#L977); API [dependencies.go:81](SmartBFT/pkg/api/dependencies.go#L81) | `TestViewFollowerProcessesBarrierAlone`, `TestViewLeaderHoldsBarrierUntilLowest`, `TestViewRestoredBarrierHoldsTheWindow`, `TestViewBarrierIgnoredWithDepthOne`, `TestControllerParksTokensBehindBarrier`, `TestControllerBarrierOfPreviousViewReleasesNothing`, `TestControllerParksStartTokensBehindRestoredBarrier`, 통합 `TestReconfigFlushesPipeline`(W=3) | 선택 인터페이스다. 애플리케이션이 `PipelineBarrier` 를 구현하지 않으면 W>1 중 설정 변경은 `VerificationSequence` 불일치 → 뷰 체인지로 떨어진다([feat-pipeline-window.md:49](SmartBFT_Pipeline/docs/pr/feat-pipeline-window.md#L49)). 통합 테스트 1개 |
| 8 | `feat/api-prev-proposal` / #11 / `f6903d8c` | **구현 완료** | [controller.go:606–615](SmartBFT/internal/bft/controller.go#L606), [view.go:972–981](SmartBFT/internal/bft/view.go#L972), [dependencies.go:96–110](SmartBFT/pkg/api/dependencies.go#L96) | `TestViewVerifiesAfterPreviousProposal`, `TestViewDepthOneNeverVerifiesAfter`, `TestViewLastProposal`, `TestProposerAssemblesAfterLastProposal`, `TestProposerReservesTheProposalNotTheBatch`, 통합 `TestPipelineChainedProposals`(W=1,4), `TestPipelineChainedLeaderRestart`, `TestPipelineChainedViewChange`, `TestAssemblerCutsBatch`(W=1,2) | 선택 인터페이스다. 이 PR 은 feat 4 가 넣은 예약 버그(깊이 1 에서도 배치 전체를 예약해 요청이 영구히 묶임)를 함께 고쳤다([feat-api-prev-proposal.md:11](SmartBFT_Pipeline/docs/pr/feat-api-prev-proposal.md#L11)). 즉 feat 4 병합(11-03)부터 이 PR(12-03)까지 main 의 **깊이 1 동작이 baseline 과 달랐다** |
| 9 | Fabric 포크 `feat/smartbft-pipeline` / PR 없음 / `523f5eee5b` | **부분 구현** | 2.3절 | `TestAssembleProposalAfter`, `TestIsBarrier`, `TestVerifyProposalAfter`, `TestPipelineConfigApply`, `TestPipelinedTxPropagation`(W=4, 4노드, 버스트 20건 + 전체 재시작) | (a) 깊이 옵션이 채널 설정이 아니라 **노드별 `orderer.yaml`** 이다. 계획은 `Options` proto 필드였다([00-summary.md:66](SmartBFT_Pipeline/docs/notes/00-summary.md#L66)). (b) 값이 유효하지 않으면 경고만 남기고 깊이 1 로 돈다([pipeline.go:59–62](wt-fabric-pipeline/orderer/consensus/smartbft/pipeline.go#L59)) → 노드별 깊이 불일치를 코드가 막지 않는다([feat-fabric-pipeline.md:50](SmartBFT_Pipeline/docs/pr/feat-fabric-pipeline.md#L50)). (c) `integration/smartbft` ginkgo 스위트를 **실행하지 않았다**(같은 문서 L65). (d) upstream PR 이 없고 `s-xoxo/fabric` 에만 push([progress.md:48](SmartBFT_Pipeline/docs/progress.md#L48)); 원격 상태는 **미확인** |
| 10 | `feat/adaptive-depth` / #12 / `3985d775` | **부분 구현** | [depthgovernor.go](SmartBFT/internal/bft/depthgovernor.go), [controller.go:951–974](SmartBFT/internal/bft/controller.go#L951), [view.go:1355–1388](SmartBFT/internal/bft/view.go#L1355) | `TestDepthGovernor`, `TestViewFollowerLag`, `TestControllerWithholdsTokensWhileFollowerLags`, `TestControllerWithoutDepthGovernor`, 통합 `TestAdaptiveDepthFollowerBehind`(W=4) | 계획(00-summary L63: 슬롯 점유율·라운드 지연 기반 AIMD, 테스트 `TestAdaptiveDepthGrowsUnderLoad`)과 다른 것이 구현됐다. 실제는 "가장 뒤처진 팔로워의 lag ≥ W 면 절반, ≤ W/2 면 +1"뿐이고 **처리량 목표 함수가 없다**([depthgovernor.go:22](SmartBFT/internal/bft/depthgovernor.go#L22), [feat-adaptive-depth.md:7](SmartBFT_Pipeline/docs/pr/feat-adaptive-depth.md#L7)). 늦게 투표하는 팔로워 하나가 리더를 깊이 1 에 묶을 수 있다(같은 문서 L38). 메트릭 없음(L40). 문서 스스로 Fabric 측정에서 이득을 보인 셀이 없다고 적는다([progress.md:72](SmartBFT_Pipeline/docs/progress.md#L72)) |

"부분 구현"으로 분류한 이유: feat 9 는 계획한 설정 전파 방식과 통합 스위트가 빠졌고, feat 10 은 "적응형 깊이"라는 이름이 약속하는 제어(부하에 맞춰 W 를 찾는 것)가 없고 뒤처짐 완화용 감속기만 있다.

### 3.2 계획에 있었으나 main 에 없는 것

| 항목 | 상태 | 근거 |
|---|---|---|
| WAL `WindowMark` 레코드 | 설계만 존재 (명시적으로 기각) | [00-summary.md:44](SmartBFT_Pipeline/docs/notes/00-summary.md#L44), [design-state-wal-window.md:13](SmartBFT_Pipeline/docs/notes/design-state-wal-window.md#L13) |
| WAL 그룹 커밋 / 압축 | 미구현 | `pkg/wal` diff 는 메트릭뿐(2.1절) |
| 리더 순환 ON 에서의 파이프라이닝 | 미구현 (검증에서 금지) | [config.go:217](SmartBFT/pkg/types/config.go#L217) |
| gap-triggered pre-prepare 재전송 | 설계만 존재 (후속 후보) | [feat-pipeline-window.md:134](SmartBFT_Pipeline/docs/pr/feat-pipeline-window.md#L134) |
| Fabric 채널 설정으로 W 전파(`Options` proto) | 설계만 존재 | [00-summary.md:66](SmartBFT_Pipeline/docs/notes/00-summary.md#L66), L90 |
| upstream `fb0b9446` 동기화 | 미구현 (브랜치만, **not merged**) | 1절 |

### 3.3 fix PR

| PR / 병합 커밋 | 브랜치 | 고친 것 | 덮는 테스트 | 비고 |
|---|---|---|---|---|
| #5 / `db03681c` | `fix/pipeline-resend-noise` | W>1 재전송이 만드는 중복 pre-prepare·이전 순번 메시지의 Warn 로그를 Debug 로 | `TestViewDuplicatePrePrepareLogLevel`, `TestViewPrevSeqPrePrepareLogLevel` | 로그 수준만 |
| #8 / `18fad70c` | `fix/view-start-race` | 뷰 시작 시점 경쟁 | `TestMultiInFlightThenLeaderDisconnect` | feat 6 병합 직후 발견 |
| #9 / `761e7d46` | `fix/follower-window` | 수용 구간을 `[low, low+4W]` 로, 하트비트 sync 임계 조정 | `TestPipelineFollowerBehindKeepsUp`, `TestFollowerBehindPipelined` | 상수 4 를 정한 분석은 코드 주석에 없다 |
| #13 / `e9bb140a` | `fix/adaptive-batch-pipeline` | 튜너가 결정을 순번으로 매칭 | `TestTunerMatchesDecisionToItsProposal`, `TestTunerDropsSamplesOfUndecidedProposals` | **lint 수정 뒤 통합 스위트를 다시 돌리지 않고 병합**(문서가 "규칙 위반"으로 기록, 사후 재실행; [progress.md:40](SmartBFT_Pipeline/docs/progress.md#L40)) |
| #14 / `ffd0f2d3` | `fix/follower-rejoin` | `MessageBacklog`(16W) — sync 뒤 뷰가 놓친 순번의 메시지를 보관 | `TestMessageBacklog*` 5개, `TestPipelineFollowerRejoinsAfterSync`, `TestPipelineFollowerTooFarBehindSyncsAgain` | 보관 메시지는 미검증 상태로 저장([backlog.go:26–27](SmartBFT/internal/bft/backlog.go#L26)) |
| #15 / `adafcdb5` | `fix/adaptive-batch-guard` | 지연 가드 G2 가 대기 요청이 있으면 양보 | `TestTunerLatencyGuardYieldsToBacklog` | **#14 병합 뒤 rebase 없이 병합**([progress.md:83](SmartBFT_Pipeline/docs/progress.md#L83)) |
| #16 / `69c93043` | `fix/processed-request-memory` | 풀이 처리된 요청을 `RequestForwardTimeout + RequestComplainTimeout` 동안 기억 | `TestPoolProcessedMemoryOffKeepsTheNewest`, `…KeepsWhatIsRecent`, `…ForgetsWhatIsOld` | W>1 에서만 켜짐([consensus.go:346–351](SmartBFT/pkg/consensus/consensus.go#L346)) |

feat 10건에 fix 7건이다. 그중 5건(#8, #9, #13, #14, #16)은 기능 병합 뒤 측정·통합 단계에서 발견된 동작 결함이다. 12-04 하루에 4건이 병합됐다. 코드가 안정됐다는 근거는 아직 없다.

---

## 4. 최대 파이프라인 윈도우 W 와 실제 동시성

### 4.1 W 의 최대값과 강제 지점

- **절대 상한은 없다.** `PipelineDepthMax` 는 `uint64` 이고([config.go:92](SmartBFT/pkg/types/config.go#L92)) `Validate` 가 거는 조건은 두 개뿐이다([config.go:216–224](SmartBFT/pkg/types/config.go#L216)): (1) W>1 이면 `LeaderRotation` 이 꺼져 있어야 한다, (2) `RequestBatchMaxCount ≤ RequestPoolSize / W`.
- 따라서 실효 상한은 `floor(RequestPoolSize / RequestBatchMaxCount)` 다. 라이브러리 기본값(풀 400, 배치 100; [config.go:108](SmartBFT/pkg/types/config.go#L108), L112)에서는 **W ≤ 4**. 풀을 키우면 얼마든지 커진다. `TestConfigurationValidatePipelineDepth` 는 `^uint64(0)` 이 풀 조건으로 거부되는 것까지만 본다.
- `AdaptiveBatch`, `AdaptiveDepth` 는 `Validate` 에서 검사하지 않는다. `AdaptiveDepth` 는 W ≤ 1 이면 배선 단계에서 무시된다([consensus.go:494](SmartBFT/pkg/consensus/consensus.go#L494)).
- Fabric 에서는 `orderer.yaml` 의 값이 채널 설정과 합쳐져 같은 `Validate` 를 거치고, 실패하면 **조용히 깊이 1** 이 된다([pipeline.go:59–62](wt-fabric-pipeline/orderer/consensus/smartbft/pipeline.go#L59)).
- **테스트가 다룬 W 는 1, 2, 3, 4 뿐이다**(`grep PipelineDepthMax\|newWindowCluster SmartBFT/test/*.go`). 뷰 체인지·재시작·배리어 통합 테스트는 전부 W=3 이다. W ≥ 5 의 정확성을 보는 테스트는 SmartBFT 저장소에 없다. 벤치가 더 큰 W 를 쓴다고 progress.md 가 적지만([progress.md:58](SmartBFT_Pipeline/docs/progress.md#L58)), 그 실행이 결함 시나리오를 포함했는지는 **미확인**.

### 4.2 실제 코드 경로

**리더: 토큰과 제안 루프**

1. `Controller.Start` 가 `leaderToken = make(chan Proposer, c.depth())` 를 만들고([controller.go:1064](SmartBFT/internal/bft/controller.go#L1064)) 고루틴 두 개를 띄운다: `run()` 과 `proposerLoop()`([controller.go:1084–1092](SmartBFT/internal/bft/controller.go#L1084)).
2. `startView` 가 리더이면 `W − min(RestoredCount, W)` 개의 토큰을 넣는다([controller.go:449–456](SmartBFT/internal/bft/controller.go#L449)).
3. `proposerLoop` 는 **고루틴 하나**다. 토큰 하나를 꺼내 `propose(view)` 를 끝까지 실행한 뒤 다음 토큰을 꺼낸다([controller.go:550–560](SmartBFT/internal/bft/controller.go#L550)). `propose` 안에서 `Batcher.NextBatch()`(블로킹, [L571](SmartBFT/internal/bft/controller.go#L571)) → `view.GetMetadata()` → `assemble` → `RequestPool.Reserve` → `view.Propose` 가 순서대로 돈다([L583–600](SmartBFT/internal/bft/controller.go#L583)).
4. 토큰은 **커밋이 아니라 전달(Deliver) 뒤에** 돌아온다: `decide` 가 `c.Deliver.Deliver` 를 호출한 다음에야 `acquireLeaderTokens(…, 1 + …)` 를 한다([controller.go:656](SmartBFT/internal/bft/controller.go#L656), [L721](SmartBFT/internal/bft/controller.go#L721)).

**뷰: 슬롯**

5. `View.Propose` 는 `head` 를 올리고 pre-prepare 를 자기 자신에게 보낸다([view.go:1462](SmartBFT/internal/bft/view.go#L1462)). 모든 메시지는 `incMsgs` 채널 하나로 들어와 **뷰 고루틴 하나**(`run`, [view.go:470–498](SmartBFT/internal/bft/view.go#L470))가 처리한다.
6. `processMsg` 의 라우팅([view.go:426–441](SmartBFT/internal/bft/view.go#L426)): `[low−W, low)` 는 `handlePrevSeqMessage`, `[low, low+4W]` 는 슬롯에 저장, 그 밖은 백로그(`waitsInBacklog`, 16W)이거나 `discoverIfSyncNeeded`.
7. `stepWindow` 는 `[low, low+W)` 를 **아래부터 순서대로** 돈다([view.go:555–592](SmartBFT/internal/bft/view.go#L555)). 슬롯이 비었거나 pre-prepare 가 없으면 그 자리에서 멈춘다(L559–565). 즉 순번 s 의 제안을 처리(검증·WAL 기록·prepare 송신)하려면 s 아래 모든 순번의 제안이 이미 처리돼 있어야 한다(접두사 규칙). 다만 s 가 `slotProposed` 인 채로 s+1 이 prepared/committed 까지 가는 것은 허용된다(L573–586 은 슬롯별로 독립).

**팔로워 수용 창**

8. 저장 창은 `[low, low+4W]`([util.go:744–754](SmartBFT/internal/bft/util.go#L744)), 처리 창은 `[low, low+W)`. 팔로워는 `low+W` 이상의 순번에는 투표하지 않는다. 리더가 W 를 넘겨 제안해도 팔로워가 고발(complain)하지는 않고 그냥 보관하거나 버린다.

**전달 순서**

9. `tryDeliver` 는 `slots[ProposalSequence]` 가 `slotCommitted` 일 때만 전달한다([view.go:1304–1323](SmartBFT/internal/bft/view.go#L1304)). 더 높은 순번이 먼저 커밋돼도 슬롯에서 기다린다. `TestPipelineDecideInOrder` 가 이 시나리오를 만든다.

### 4.3 여러 시퀀스가 정말 동시에 합의되는가

**네트워크 라운드 수준에서는 그렇다.** 리더는 순번 s 가 전달되기 전에 s+1 … s+W−1 의 pre-prepare 를 내보내고, 각 노드는 그 순번들의 prepare/commit 을 서로 겹쳐서 주고받는다(`TestMultiInFlightBasic`, `TestPipelineLeaderStopsAtWindow` 가 "동시에 W 개가 in-flight 이고 W+1 번째는 나가지 않는다"를 본다).

**노드 내부 처리 수준에서는 아니다.** 실제 동시성을 묶는 것은 다음이다.

| 제약 | 코드 근거 | 결과 |
|---|---|---|
| 뷰 고루틴이 하나 | [view.go:482–497](SmartBFT/internal/bft/view.go#L482) | 모든 슬롯의 제안 검증, WAL 기록, 서명이 한 고루틴에서 차례로 실행된다 |
| 제안 검증이 인라인 | [view.go:790](SmartBFT/internal/bft/view.go#L790) → `applicationVerify` L972 | 애플리케이션 검증(Fabric 이면 블록 내 트랜잭션 검증)이 뷰 고루틴을 점유 |
| WAL 기록이 인라인·동기 | [view.go:820](SmartBFT/internal/bft/view.go#L820), [L918](SmartBFT/internal/bft/view.go#L918) → [state.go:68](SmartBFT/internal/bft/state.go#L68) → `Append` 가 뮤텍스 아래서 `logFile.Sync()`([writeaheadlog.go:421](SmartBFT/pkg/wal/writeaheadlog.go#L421), [L481](SmartBFT/pkg/wal/writeaheadlog.go#L481)) | 슬롯당 fsync 2회(제안 레코드, 커밋 레코드)가 직렬. 그룹 커밋 없음 |
| 제안 서명이 인라인 | [view.go:890](SmartBFT/internal/bft/view.go#L890) | 직렬 |
| **전달이 뷰 고루틴을 막는다** | `tryDeliver` → [view.go:1317](SmartBFT/internal/bft/view.go#L1317) → `Controller.Decide` 가 `delivered` 채널이 닫힐 때까지 대기([controller.go:1174–1178](SmartBFT/internal/bft/controller.go#L1174)); `decisionChan` 용량 1([L1065](SmartBFT/internal/bft/controller.go#L1065)) | `Application.Deliver` 가 도는 동안 **그 노드의 모든 슬롯 진행이 멈춘다**. 주석도 "Delivery blocks the view, as it did" 라고 적는다([view.go:1302](SmartBFT/internal/bft/view.go#L1302)) |
| 토큰이 전달 뒤 반환 | [controller.go:721](SmartBFT/internal/bft/controller.go#L721) | 리더의 in-flight 수는 "제안됨 − 리더가 전달 완료한 것". 리더의 전달이 느리면 창이 그만큼 닫힌다 |
| 제안 고루틴이 하나 | [controller.go:550](SmartBFT/internal/bft/controller.go#L550) | 배치 구성·조립이 직렬. 배치가 차지 않으면 `NextBatch` 가 타임아웃까지 기다리고 그동안 다음 토큰은 대기 |
| 접두사 규칙 | [view.go:559–565](SmartBFT/internal/bft/view.go#L559) | pre-prepare 하나가 유실되면 그 위 순번은 전부 처리 중단. 복구는 하트비트 주기 재전송([view.go:688](SmartBFT/internal/bft/view.go#L688)) 또는 sync |
| 배리어 | [view.go:566](SmartBFT/internal/bft/view.go#L566), L588 | 설정 블록 전후로 창이 비워진다 |

유일하게 병렬로 도는 것은 commit 서명 검증이다(`stepCommits` 가 투표마다 고루틴 생성, [view.go:946](SmartBFT/internal/bft/view.go#L946)). 이것은 **baseline 에도 있던 것**이다([wt-baseline view.go:544](wt-baseline/internal/bft/view.go#L544)). 포크가 새로 병렬화한 CPU·디스크 작업은 없다.

정리: 이 구현은 "합의 인스턴스의 병렬 실행"이 아니라 **"네트워크 왕복 대기 시간의 중첩"**이다. 이득은 왕복 지연(RTT)이 지배적일 때만 나온다. 로컬 처리(검증·fsync·Deliver)가 지배적인 환경에서는 W 를 키워도 같은 단일 고루틴을 통과하므로 이득이 구조적으로 제한된다. 논문이 "병렬 합의"라는 표현을 쓰면 심사자가 이 점을 바로 지적할 것이다.

공정하게 적어 둘 것: 문서는 1차 벤치에서 Deliver 가 차지한 시간 비중이 작아 `Decide` 블로킹이 병목이 아니었고, RTT 가 0 인 셀은 CPU 경합으로 무효였다고 기록한다([progress.md:58](SmartBFT_Pipeline/docs/progress.md#L58); 수치와 측정의 타당성은 실험 검토 문서의 범위라 여기서 인용하지 않는다). 그 벤치의 애플리케이션이 Deliver 에서 무엇을 하는지, 그리고 Deliver 가 블록을 원장에 쓰는 Fabric 에서의 비중은 이 검토에서 **미확인**이다. 구조적 사실(전달 중 뷰 정지, 토큰의 전달 후 반환)은 측정과 무관하게 코드에 있다.

---

## 5. W=1 에서 원본과의 기능·프로토콜 호환성

### 5.1 새 동작을 가르는 플래그와 분기

기본값은 `PipelineDepthMax: 1`, `AdaptiveBatch: false`, `AdaptiveDepth: false`([config.go:128–130](SmartBFT/pkg/types/config.go#L128)). `0` 은 1 로 취급된다(L135–140).

**W 로 가려진 분기 (W=1 이면 꺼짐)**

| 분기 | 위치 | W=1 에서 |
|---|---|---|
| pre-prepare 재전송 틱 | [view.go:335](SmartBFT/internal/bft/view.go#L335) | `resendTick == nil` |
| 수용 창 `acceptDepth` | [util.go:749](SmartBFT/internal/bft/util.go#L749) | 1 (baseline 의 "다음 순번"과 같음) |
| 처리 창 `stepWindow` | [view.go:557](SmartBFT/internal/bft/view.go#L557) | 순번 1개 |
| 배리어 | [view.go:597](SmartBFT/internal/bft/view.go#L597), [controller.go:977](SmartBFT/internal/bft/controller.go#L977) | 무시 |
| `VerifyProposalAfter` / `AssembleProposalAfter` | [view.go:973](SmartBFT/internal/bft/view.go#L973), [controller.go:607](SmartBFT/internal/bft/controller.go#L607) | 호출 안 함 |
| 요청 예약 | [controller.go:590](SmartBFT/internal/bft/controller.go#L590) | 안 함 |
| `MessageBacklog` | [backlog.go:45–50](SmartBFT/internal/bft/backlog.go#L45), [consensus.go:477](SmartBFT/pkg/consensus/consensus.go#L477) | `nil` |
| 처리된 요청 기억 | [consensus.go:346–351](SmartBFT/pkg/consensus/consensus.go#L346) | 0 (기존 동작) |
| `DepthGovernor`, `followerNext` | [consensus.go:494](SmartBFT/pkg/consensus/consensus.go#L494), [view.go:342](SmartBFT/internal/bft/view.go#L342) | `nil` |
| `ViewData.in_flight` 송신 | [viewchanger.go:489–497](SmartBFT/internal/bft/viewchanger.go#L489) | 비움 |
| 하트비트 sync 임계 | [heartbeatmonitor.go:239](SmartBFT/internal/bft/heartbeatmonitor.go#L239) | 1 (조건식이 baseline 과 동치) |
| 중복 pre-prepare 로그 수준 | `storePrePrepare` [view.go:641](SmartBFT/internal/bft/view.go#L641) | Warn 유지 |
| `BatchTuner` | [consensus.go:513](SmartBFT/pkg/consensus/consensus.go#L513) (`AdaptiveBatch` 로 가림) | `nil` |

**플래그로 가려지지 않은 변경 (W=1 에서도 실행되는 새 코드)**

| 변경 | 위치 | baseline 과의 차이 |
|---|---|---|
| 뷰의 상태기계 자체 | [view.go](SmartBFT/internal/bft/view.go) 전반 | baseline 의 블로킹 `processPrepares`/`processCommits`(`wt-baseline` view.go L445, L524)가 사라지고 W=1 도 슬롯 코드(`stepWindow`→`stepPrepares`→`stepCommits`→`tryDeliver`)를 탄다. "W=1 은 옛 경로"가 아니라 **"새 경로에 W=1 을 넣은 것"**이다 |
| 제안 고루틴 분리 | [controller.go:1060](SmartBFT/internal/bft/controller.go#L1060), L1089 | baseline 은 `run()` 의 select 안에서 `case <-c.leaderToken: c.propose()` 였다([wt-baseline controller.go:496](wt-baseline/internal/bft/controller.go#L496), `controllerDone.Add(1)` L798). 지금은 W=1 에서도 별도 고루틴. 제안과 `decide`/`changeView`/`sync` 의 상호 배제가 달라졌다 |
| `Batcher.Reset()` 순서 | [controller.go:496](SmartBFT/internal/bft/controller.go#L496) | `startView` 앞으로 이동. 위 고루틴 분리가 만든 교착을 막으려는 수정([feat-pipeline-window.md:149](SmartBFT_Pipeline/docs/pr/feat-pipeline-window.md#L149)) |
| `Restore` 전면 재작성 | [state.go:198–266](SmartBFT/internal/bft/state.go#L198) | W=1 에서도 fold + 체크포인트 필터. 전달이 끝난 순번의 낡은 레코드를 버리는 것은 baseline 과 **다른 결과**(문서의 "편차 4번", [design-state-wal-window.md:144](SmartBFT_Pipeline/docs/notes/design-state-wal-window.md#L144)) |
| 뷰 체인지 레코드가 마지막일 때 in-flight 복원 | [state.go:275](SmartBFT/internal/bft/state.go#L275) | baseline 에 없던 동작("편차 5번") |
| `StorePrepares` 의 뷰 일치 검사 | [util.go:300–305](SmartBFT/internal/bft/util.go#L300) | commit 의 뷰가 제안 메타데이터의 뷰와 다르면 prepared 표시를 거부. 깊이와 무관하게 적용 |
| `InFlight.clearAbove`, `pruneDelivered` | [controller.go:492](SmartBFT/internal/bft/controller.go#L492), L663 | 호출 자체는 무조건. W=1 에서 결과가 같다는 것은 문서 주장([feat-pipeline-window.md:33](SmartBFT_Pipeline/docs/pr/feat-pipeline-window.md#L33)) |
| `CheckInFlight` 재구현 | [viewchanger.go:943–954](SmartBFT/internal/bft/viewchanger.go#L943) | `CheckInFlightPrefix(…, 1)` 의 래퍼로 교체. 조건 A1/A2/B 의 계산 코드가 새로 쓰였다 |
| 접두사 커밋 루프·"체크포인트가 앞섰으면 통과" 분기 | [viewchanger.go:1318–1336](SmartBFT/internal/bft/viewchanger.go#L1318), L1411–1415 | W=1 에서도 실행 |
| 메트릭·배처 파라미터 구조 | [batcher.go:93](SmartBFT/internal/bft/batcher.go#L93), [requestpool.go:318](SmartBFT/internal/bft/requestpool.go#L318) | 관측·구조 변경. `Size()` 가 락 없이 읽는다 |

문서도 W=1 편차를 여섯 가지 인정한다: feat 4 의 3개(이전 순번 응답의 슬롯 선택, 죽어가는 뷰로의 제안 억제, 늦은 중복 pre-prepare 경고 1회; [decisions-2026-11-02.md:10](SmartBFT_Pipeline/docs/notes/decisions-2026-11-02.md#L10)), `Batcher.Reset` 순서(R8; [decisions-2026-11-04.md:9](SmartBFT_Pipeline/docs/notes/decisions-2026-11-04.md#L9)), 편차 4번([design-state-wal-window.md:144](SmartBFT_Pipeline/docs/notes/design-state-wal-window.md#L144)), 편차 5번([design-viewchange-multi-inflight.md:289](SmartBFT_Pipeline/docs/notes/design-viewchange-multi-inflight.md#L289)). 편차 번호 자체도 문서마다 다르다(`design-state-wal-window.md` L152 는 "편차 1~3"을 R8·히스토그램 범위 비교·PR #5 로 적는다). 그런데 같은 문서들이 다음과 같이도 쓴다.

- "`if W==1`/`W>1` 분기는 설계 §2.2 의 두 곳뿐"([feat-pipeline-window.md:54](SmartBFT_Pipeline/docs/pr/feat-pipeline-window.md#L54)) — 위 표대로 W 분기는 10곳이 넘고, 분기 없이 바뀐 곳이 더 많다. feat 4 시점의 문장이 갱신되지 않았다.
- "W=1 에서 WAL 바이트열·복원 결과가 baseline 과 동일"([design-state-wal-window.md:6](SmartBFT_Pipeline/docs/notes/design-state-wal-window.md#L6)) — 같은 문서가 편차 4번(복원 결과가 다름)을 기록한다. 자기모순이다.

### 5.2 프로토콜(전송·WAL) 형식

- `messages.proto` 의 변경은 **`InFlightEntry` 메시지 추가와 `ViewData.in_flight = 6` 한 필드뿐**이다([messages.proto:66–80](SmartBFT/smartbftprotos/messages.proto#L66)). `PrePrepare`, `Prepare`, `Commit`, `SavedMessage`, `ProposedRecord` 는 그대로다. 새 필드 번호는 기존 번호와 충돌하지 않고, 4·5번 필드는 유지된다.
- W=1 노드는 `in_flight` 를 채우지 않는다([viewchanger.go:489](SmartBFT/internal/bft/viewchanger.go#L489)의 `if v.depth() > 1`). 따라서 W=1 포크 노드가 내보내는 메시지의 **스키마**는 baseline 과 같다. 이것은 스키마 분석 결과이지 바이트 비교 결과가 아니다.
- WAL 레코드 형식은 바뀌지 않았고 W=1 이면 제안 레코드가 항상 절단점이다(`seq == v.ProposalSequence`, [view.go:820](SmartBFT/internal/bft/view.go#L820)).
- **혼합 배포 처리**: `ValidateInFlightEntries`([viewchanger.go:823–856](SmartBFT/internal/bft/viewchanger.go#L823))가 (a) 내 W=1 인데 목록이 온 경우, (b) 내 W>1 인데 단일 필드만 온 경우를 거부한다. 주석은 "Nodes of a cluster must run with the same depth"라고 적는다. 거부는 **그 뷰 데이터를 버리는 것**이지 깊이 협상이 아니다. 깊이가 섞인 클러스터에서 in-flight 가 있는 채 뷰 체인지가 나면 정족수의 뷰 데이터가 모이지 않을 수 있다. 정상 경로에서도 W=1 팔로워는 수용 창이 1 이라 리더의 뒤 순번을 버린다(Fabric 문서가 인정, [feat-fabric-pipeline.md:50](SmartBFT_Pipeline/docs/pr/feat-fabric-pipeline.md#L50)).
- 깊이를 맞추는 수단은 **운영 규칙뿐**이다. 깊이는 메시지에 실리지 않고, 핸드셰이크나 버전 필드가 없다. upstream 은 baseline 뒤에 프로토콜 버전 필드를 넣었지만(`version = 11`) 포크 main 에는 없다(1절).
- 수정하지 않은 **baseline 스냅샷** 바이너리와 섞였을 때: proto3 는 모르는 필드를 무시하므로 baseline 노드는 `in_flight = 6` 을 보지 못하고 4·5번(첫 항목)만 읽을 것이다. 즉 포크의 "혼합 배포 거부"는 **포크 바이너리끼리만** 동작한다. 이 조합의 동작을 확인하는 테스트는 없다 — **미확인**.
- **현재 upstream**(`fb0b9446`) 바이너리와는 애초에 같은 클러스터에 설 수 없다. upstream 은 #757 에서 메시지에 프로토콜 버전을 넣고 #761(`e1965fed`)에서 버전 2 만 받도록 했으며, 버전이 없는 메시지는 "without a protocol version, ignoring its messages" 경고와 함께 버린다(`git -C SmartBFT show e1965fed -- internal/bft/controller.go`). 포크 main 은 버전 필드가 없으므로 현재 upstream 노드에게 무시된다. "원본과 프로토콜 호환"이라는 말은 2026-11-01 스냅샷에 대해서만 성립한다.

### 5.3 있는 증거

| 증거 | 무엇을 확인하나 |
|---|---|
| [test/message_histogram_test.go](SmartBFT/test/message_histogram_test.go) `TestMessageHistogramMatchesBaseline` (L56) | 두 시나리오(`basic`: 요청 1건·4노드, `in_flight_then_view_change`)에서 **메시지 종류별 송신 개수**를 baseline 태그에서 5회 기록한 범위와 비교. 5회가 일치한 종류는 정확 일치, 아니면 ±3, 보조·하트비트 류는 상한 + 3 |
| `TestRestoreDepthOneMatchesBaseline` ([state_window_test.go:254](SmartBFT/internal/bft/state_window_test.go#L254)) | WAL 모양 4개 + 오류 1개에 대해 새 `Restore` 결과가 **손으로 적은 기대값**과 같은지 |
| `TestViewTruncatesAtLowestOpenSequence` ([view_window_internal_test.go:851](SmartBFT/internal/bft/view_window_internal_test.go#L851)) | 깊이 1 에서 `Save` 의 `truncateTo` 인자가 `[true, true, true]` 인지 |
| `TestViewDepthOneNeverVerifiesAfter`, `TestViewBarrierIgnoredWithDepthOne`, `TestMessageBacklogOffAtDepthOne`, `TestControllerBarrierIgnoredWithDepthOneOrWithoutDetector`, `TestControllerWithoutDepthGovernor`, `TestAdaptiveBatchOffIsBaseline`, `TestProposerReservesTheProposalNotTheBatch`(깊이 1 케이스) | 개별 분기가 깊이 1 에서 꺼지는지 |
| `TestValidateInFlightEntries` ([viewchanger_window_test.go:208](SmartBFT/internal/bft/viewchanger_window_test.go#L208)) | 혼합 뷰 데이터 거부 (단위) |
| 기존 upstream 테스트 스위트 | progress.md 는 통과했다고 기록. 단 upstream 테스트 `TestRestartKeepsViewAndInFlightProposal` 은 편차 4번 때문에 **테스트 쪽을 고쳤다**([design-state-wal-window.md:144–152](SmartBFT_Pipeline/docs/notes/design-state-wal-window.md#L144)) |

### 5.4 그 증거가 입증하지 못하는 것

1. **바이트 동일성.** 히스토그램은 개수만 센다. 메시지 내용, 필드 값, 송신 순서, 수신자별 분포를 비교하지 않는다. "W=1 은 baseline 과 같은 메시지를 보낸다"는 주장의 증거가 아니라 "같은 수를 보낸다"의 증거다. 그것도 ±3 허용이 섞여 있다.
2. **WAL 바이트 동일성.** WAL 내용을 baseline 실행과 비교하는 테스트는 없다(`state_window_test.go`, `view_window_internal_test.go` 에 바이트 비교 없음). 절단 플래그 3개와 손으로 쓴 복원 기대값 5행이 전부다. 기대값을 baseline 코드를 돌려 얻은 것이 아니므로 "baseline 과 같다"가 아니라 "작성자가 baseline 이 이럴 것이라 본 값과 같다"이다.
3. **리더 순환 ON 의 W=1.** 라이브러리 기본값은 `LeaderRotation: true, DecisionsPerLeader: 3` 인데([config.go:124–125](SmartBFT/pkg/types/config.go#L124)) 히스토그램 테스트는 순환을 끄고 돈다. 순환·블랙리스트 경로(`verifyPrevCommitSignatures`, `verifyBlacklist`)가 새 슬롯 상태기계 위에서 baseline 과 같은지는 기존 upstream 테스트 통과에만 의존한다. 동등성을 겨냥한 테스트는 없다.
4. **부하·경합 상황.** 히스토그램 시나리오는 요청 1건 수준이다. 제안 고루틴 분리가 만드는 새 인터리빙(제안 중 뷰 체인지, 제안 중 sync, 제안 중 reconfig)은 요청이 몰릴 때 드러난다. 이를 W=1 에서 baseline 과 비교한 테스트는 없다.
5. **재시작·reconfig·sync 경로의 동등성.** 히스토그램 두 시나리오에 없다.
6. **혼합 버전 클러스터.** baseline 바이너리와 포크(W=1) 바이너리를 섞은 통합 테스트, 롤링 업그레이드 테스트는 없다. 호환 주장은 스키마 분석에만 근거한다 — 실동작 **미확인**.
7. **안전성.** 위 전부는 "관측된 실행에서 차이가 없었다"이다. 새 상태기계가 W=1 에서 baseline 과 같은 전이 집합을 갖는다는 논증(정제 관계)은 문서에도 없다.
8. **이력상 반례.** feat 4 병합부터 PR #11 까지 한 달간 main 은 깊이 1 에서 요청을 영구 예약하는 결함을 갖고 있었고([feat-api-prev-proposal.md:11](SmartBFT_Pipeline/docs/pr/feat-api-prev-proposal.md#L11)), 그 기간에도 히스토그램 테스트는 통과했다. 이 테스트가 W=1 회귀를 잡아내는 능력이 약하다는 직접 증거다.

결론: "W=1 에서 기능 호환"은 **그럴 개연성이 있는 수준**이고, "프로토콜 호환"은 전송 스키마에 한해 성립한다. "W=1 은 원본과 동일"이라는 문장은 현재 증거로 쓸 수 없다. 정확한 표현은 "W=1 은 새 구현을 창 크기 1 로 돌린 것이며, 문서화된 편차 6건을 제외하고 두 시나리오에서 메시지 개수가 일치했다"이다.

---

## 6. 합의 단계별 병렬화 여부

"병렬"은 서로 다른 순번의 같은 단계가 한 노드 안에서 동시에 실행될 수 있음을, "중첩"은 한 노드 안에서는 직렬이지만 네트워크 대기가 겹침을 뜻한다.

| 단계 | 순번 간 | 코드 근거 | 비고 |
|---|---|---|---|
| 요청 풀 → 배치 구성 | **직렬** | `proposerLoop` 한 고루틴, `Batcher.NextBatch()` 블로킹 [controller.go:550–571](SmartBFT/internal/bft/controller.go#L550); 풀은 단일 락 [requestpool.go:352](SmartBFT/internal/bft/requestpool.go#L352) | 예약(`Reserve`)으로 중복 제안만 막는다 |
| 제안 조립 (`AssembleProposal[After]`) | **직렬** | [controller.go:584](SmartBFT/internal/bft/controller.go#L584), L606 | 직전 제안에 체인되므로(`LastProposal`) 본질적으로 순차 |
| pre-prepare 송신 | 중첩 | 리더가 자기 슬롯을 처리한 뒤 브로드캐스트 [view.go:829–831](SmartBFT/internal/bft/view.go#L829) | s 전달 전에 s+1 … 송신 가능 |
| 제안 검증 (`VerifyProposal[After]`, 메타데이터·검증 순번 검사) | **직렬** | 뷰 고루틴 인라인 [view.go:790](SmartBFT/internal/bft/view.go#L790), L972; 접두사 순서 강제 L557–565 | s 가 처리돼야 s+1 을 검증 |
| WAL 기록 (제안 레코드) | **직렬** | [view.go:820](SmartBFT/internal/bft/view.go#L820) → [writeaheadlog.go:421](SmartBFT/pkg/wal/writeaheadlog.go#L421), L481 | 레코드마다 fsync. 그룹 커밋 없음 |
| prepare 수집 | 중첩 | 슬롯별 `prepares` 투표 집합, 논블로킹 드레인 [view.go:856–869](SmartBFT/internal/bft/view.go#L856) | 여러 슬롯의 투표가 섞여 도착해도 된다. 처리는 한 고루틴 |
| 제안 서명 (`SignProposal`) | **직렬** | [view.go:890](SmartBFT/internal/bft/view.go#L890) | 인라인 |
| WAL 기록 (커밋 레코드) | **직렬** | [view.go:918](SmartBFT/internal/bft/view.go#L918) | 인라인 fsync |
| commit 서명 검증 | **병렬** (baseline 과 동일) | 투표마다 고루틴 [view.go:946](SmartBFT/internal/bft/view.go#L946); baseline [view.go:544](wt-baseline/internal/bft/view.go#L544) | 포크의 기여가 아니다. 슬롯이 여럿이라 고루틴 수가 늘 뿐 |
| commit 수집 | 중첩 | `verifiedSigs` 채널 → `acceptVerifiedSig` [view.go:671](SmartBFT/internal/bft/view.go#L671) | 결과 반영은 한 고루틴 |
| 전달 (`Decide` → `Application.Deliver`) | **직렬 + 뷰 전체 정지** | [view.go:1317](SmartBFT/internal/bft/view.go#L1317), [controller.go:1174](SmartBFT/internal/bft/controller.go#L1174), L656; `MutuallyExclusiveDeliver` 는 `syncLock` 아래 | 순서대로 한 건씩. 전달 중 다른 슬롯의 메시지는 `incMsgs` 에 쌓인다 |
| 풀에서 전달된 요청 제거, 토큰 반환 | **직렬** | [controller.go:661](SmartBFT/internal/bft/controller.go#L661), L721 | 컨트롤러 `run` 고루틴 |
| 뷰 체인지 (뷰 데이터 수집·판정) | **직렬, 창 전체 중단** | `abortView` 가 토큰을 비운다([controller.go:502](SmartBFT/internal/bft/controller.go#L502)); `CheckInFlightPrefix` [viewchanger.go:993](SmartBFT/internal/bft/viewchanger.go#L993) | 판정은 순번별 반복이지만 한 함수 안 |
| 뷰 체인지 (in-flight 접두사 커밋) | **직렬** | 접두사를 한 건씩 `commitInFlightProposal` [viewchanger.go:1318–1336](SmartBFT/internal/bft/viewchanger.go#L1318); 건마다 임시 뷰를 만들고 `<-v.Ticker` 를 두 번 기다린다(L1495 부근) | 접두사가 길수록 뷰 체인지가 그만큼 길어진다. 접두사 위 순번은 폐기 후 재제안(D1, [controller.go:492](SmartBFT/internal/bft/controller.go#L492)) |
| sync | **직렬, 창 전체 중단** | `Controller.sync` [controller.go:741](SmartBFT/internal/bft/controller.go#L741); sync 뒤 `maybePruneInFlight` L849 | sync 중 도착 메시지는 백로그(16W)에만 남는다 |
| 재구성(reconfig) | **직렬 (배리어)** | [view.go:566](SmartBFT/internal/bft/view.go#L566), L588; [controller.go:994–1019](SmartBFT/internal/bft/controller.go#L994) | 설정 제안은 혼자 결정. 앱이 `PipelineBarrier` 를 구현했을 때만 |
| 리더 순환·블랙리스트 | W>1 에서 **사용 불가** | [config.go:217](SmartBFT/pkg/types/config.go#L217) | 병렬화 대상 자체가 아님 |

한 줄 요약: **순번 간에 겹치는 것은 prepare/commit 의 네트워크 왕복뿐이고, 새로 병렬화된 계산·저장 단계는 없다.** 조립, 검증, 서명, WAL, 전달은 모두 baseline 과 같은 단일 고루틴 직렬 구조를 유지한다.

---

## 심사자 관점의 지적

1. **"파이프라이닝"의 실체는 네트워크 대기 중첩이다.** 모든 슬롯이 뷰 고루틴 하나를 공유하고([view.go:482](SmartBFT/internal/bft/view.go#L482)), 검증·fsync·서명이 인라인이며, `Application.Deliver` 동안 전 슬롯이 멈춘다([controller.go:1174](SmartBFT/internal/bft/controller.go#L1174)). 토큰도 전달 뒤에야 돌아온다(L721). 유일한 병렬 구간(commit 서명 검증)은 원본에 이미 있었다. 처리량 이득이 RTT 가 큰 구간에만 나타날 구조인데, 그 구간은 WAN BFT 에서 이미 잘 알려진 최적화 영역이다. "W 배 병렬 합의"로 읽히는 서술은 코드와 맞지 않는다.

2. **W=1 호환성 주장이 증거보다 강하다.** W=1 은 옛 코드를 타지 않는다. 뷰 상태기계, 제안 고루틴, `Restore`, `CheckInFlight` 가 전부 새 코드이고 플래그로 가려지지 않는다(5.1절). 증거는 두 시나리오의 메시지 **개수** 비교(±3 허용 포함)와 손으로 쓴 복원 기대값이다. 문서는 편차 6건을 인정하면서 다른 곳에서는 "WAL 바이트열·복원 결과 동일", "분기는 두 곳뿐"이라고 쓴다. 게다가 깊이 1 에서 요청을 영구 예약하던 결함이 한 달간 main 에 있었는데 이 테스트는 잡지 못했다.

3. **SmartBFT 의 기본 운용 모드에서 쓸 수 없다.** W>1 은 `LeaderRotation=false` 를 요구한다([config.go:217](SmartBFT/pkg/types/config.go#L217)). 라이브러리 기본값은 순환 ON 이다(L124). 리더 순환과 블랙리스트는 SmartBFT 가 PBFT 대비 내세우는 특징인데, 그것을 끈 구성에서만 성립하는 결과다. 논문은 이 범위 제한을 초록 수준에서 밝혀야 하고, 순환 OFF baseline 과만 비교해야 한다.

4. **깊이 W 가 합의되지 않는 지역 설정이다.** 메시지에 실리지 않고, 버전·핸드셰이크가 없으며, Fabric 에서는 노드별 `orderer.yaml` 값이고 유효하지 않으면 경고만 남기고 깊이 1 로 떨어진다([pipeline.go:59](wt-fabric-pipeline/orderer/consensus/smartbft/pipeline.go#L59)). 깊이가 어긋난 클러스터는 정상 경로에서 팔로워가 뒤 순번을 버리고, 뷰 체인지에서는 서로의 뷰 데이터를 거부한다([viewchanger.go:823](SmartBFT/internal/bft/viewchanger.go#L823)). 채널 설정 변경 하나(예: 순환을 켜거나 풀 크기를 줄임)가 반영 시점 차이로 이런 상태를 만들 수 있는지에 대한 분석·테스트가 없다. 재시작 사이에 W 를 낮추면 in-flight 가 있을 때 기동이 실패한다([state.go:427](SmartBFT/internal/bft/state.go#L427)).

5. **검증된 W 의 범위가 좁고 결함 모델이 약하다.** 통합 테스트는 W ∈ {1,2,3,4}, 결함 시나리오는 전부 W=3, 4노드(f=1)다. 결함은 메시지 유실·단절·재시작뿐이고, 파이프라인 통합 테스트에 비잔틴 리더(슬롯 간 이중 제안, 창 초과 제안, 순번 건너뛰기)가 없다(`grep -i byzantine\|equivocat test/pipeline_*.go` 0건; 단위 `TestCheckInFlightPrefix` 에 비잔틴 보고 1케이스). 접두사 규칙·D1(상위 순번 폐기)의 안전성은 주석과 설계 문서의 논증이며 정형 명세나 모델 체킹이 없다. "테스트 통과"를 "안전성 증명"으로 쓸 수 없다.

6. **기반이 낡았고, 가장 많이 고친 영역이 upstream 에서 다시 쓰였다.** baseline 은 2026-11-01 스냅샷이고 upstream 은 그 뒤 33 커밋에서 뷰 체인지·복원·상태 전송을 재설계하고 프로토콜 버전을 넣었다. 동기화 브랜치는 병합되지 않았고 문서가 간헐 실패(원인 미확정)를 기록한다. 포크가 "편차"로 고친 baseline 결함은 upstream 수정과 중복된다. 현재 upstream 대비로 다시 평가하지 않으면 "원본 대비 개선"의 기준선이 무엇인지 공격받는다.

7. **문서와 코드의 불일치가 여럿 남아 있다.** (a) `config.go` 의 필드 주석이 지금도 "pipelining … is not implemented yet: the field is plumbing only"라고 적는다([config.go:90–94](SmartBFT/pkg/types/config.go#L90)). (b) `00-summary.md` 와 `progress.md` 의 feat 번호가 다르다(7–10). (c) 00-summary 가 계획한 `WindowMark` 레코드, AIMD 기반 adaptive depth, Fabric `Options` proto 는 구현되지 않았거나 다른 것으로 대체됐는데 요약 문서는 그대로다. (d) feat 10 은 이름과 달리 처리량 목표가 없는 감속기이고 문서 스스로 이득이 없었다고 적는다. 기여 목록에 넣으면 방어하기 어렵다.

8. **구현이 아직 움직이고 있다.** feat 10건에 fix 7건, 그중 4건이 검토 당일(12-04) 병합됐고, 2건은 프로젝트 자신의 병합 규칙을 어겼다고 기록돼 있다(#13 재실행 생략, #15 rebase 생략). 수용 창 `4W`, 백로그 `16W`, 무시 한계 `3W`([util.go:744–777](SmartBFT/internal/bft/util.go#L744))는 코드 주석에 도출 근거가 없는 상수다. Fabric 쪽은 `integration/smartbft` 스위트를 돌리지 않았다. 이 상태의 측정 결과는 "특정 커밋의 스냅샷"으로만 인용할 수 있다.

---

## 미확인 항목

- 모든 테스트의 실제 통과 여부(이 검토에서 실행하지 않음; progress.md 의 자기 기록에만 근거).
- W ≥ 5 에서의 정확성(SmartBFT 저장소 테스트에 없음). 벤치가 큰 W 를 결함 시나리오와 함께 돌렸는지.
- W=1 포크와 baseline 바이너리의 전송 바이트·WAL 바이트 동일성(비교 테스트 없음).
- baseline 스냅샷 바이너리와 포크 바이너리를 섞은 클러스터의 실제 동작, 롤링 업그레이드(테스트 없음). 현재 upstream 과는 버전 필드 때문에 섞일 수 없다(5.2절).
- 리더 순환 ON + W=1 경로가 baseline 과 동등한지(전용 테스트 없음).
- 포크의 편차 4·5번 수정과 upstream 의 해당 수정(#753, #748)이 같은 동작인지. 문서는 편차 5번이 upstream #748 과 같다고 주장하지만([design-viewchange-multi-inflight.md:289](SmartBFT_Pipeline/docs/notes/design-viewchange-multi-inflight.md#L289)) 두 구현을 비교하는 테스트는 없다.
- Fabric 포크의 원격(`s-xoxo/fabric`) push 상태와 GitHub PR #1–#17 의 실제 상태(로컬 병합 커밋과 문서만 확인).
- Fabric `integration/smartbft` 스위트 결과(문서가 "실행하지 않음"으로 기록).
- Fabric 기본 채널 설정에서 `LeaderRotation` 값(확인하지 않음).
