# 04. WAL 및 장애 복구 — feat 5 (질문 21–26)

- 검토일: 2026-12-04
- 대상: `SmartBFT` 포크 main `69c93043`, 비교 기준 `baseline` 태그 `32a628d6` (`wt-baseline/`)
- 방법: 코드와 문서의 정적 독해만 했다(git, grep, sed). 빌드, 테스트, 벤치는 돌리지 않았다. 따라서 이 문서의 "테스트가 있다"는 "그 테스트가 저장소에 있고 PR 문서가 통과를 보고한다"는 뜻이지, 검토자가 통과를 재확인했다는 뜻이 아니다.
- 표기: **확인** = 코드에서 직접 읽음. **반례 가능성 있음** = 코드 독해로 도출한 일정이며 실행으로 재현하지 않음. **미확인** = 근거를 찾지 못했거나 판단에 실행이 필요함.
- 링크는 `/Users/liam/Desktop/smartbft` 기준 상대 경로다.

## 한 줄 판정

쓰기 선행(write-ahead) 순서는 원본 그대로 지켜지고, 체크포인트 필터가 원본의 stale pre-prepare 결함(upstream #752)을 막는다. 그러나 (1) 복구 경로의 안전성은 논증과 단일 노드·1회·정상 종료 재시작 테스트 7개에만 기대고 있고, (2) 뷰가 바뀐 뒤의 stale 복원은 남아 있으며, (3) W>1 에서 WAL 이 잘리지 않는 문제와 fsync 비용은 측정된 적이 없다(독립 벤치는 WAL 을 아예 쓰지 않는다). "복구가 안전하다"는 현재 증명된 명제가 아니다.

---

## 21. 파이프라인 실행 중 크래시 시 WAL 에 기록되는 시퀀스별 상태

### 21.1 레코드 종류 (전부 4종, proto 무변경)

`smartbftprotos.SavedMessage` 의 oneof 는 baseline 과 같다. `git diff baseline HEAD -- smartbftprotos/messages.proto` 는 `InFlightEntry` 메시지와 `ViewData.in_flight = 6` 만 추가한다(네트워크 메시지이고 WAL 레코드가 아니다). WAL 전용 레코드(설계 초안의 `WindowMark`)는 채택되지 않았다.

| 레코드 | 내용 | 쓰는 곳 | truncateTo | 쓰는 시점 (송신 대비) |
|---|---|---|---|---|
| `proposed_record` | 받은 `PrePrepare` 전체 + 내가 보낼 `Prepare` | `processProposal`, [view.go:820](SmartBFT/internal/bft/view.go#L820) | `seq == v.ProposalSequence` | 저장 **후** 리더는 pre-prepare 를 방송([view.go:829](SmartBFT/internal/bft/view.go#L829)), prepare 는 그 뒤 `stepWindow` 에서 방송 |
| `commit` | 내 `Commit` (다이제스트, 내 서명 포함) | `stepPrepares`, [view.go:918](SmartBFT/internal/bft/view.go#L918) | false | 저장 **후** commit 방송 |
| `view_change` | `ViewChange{NextView}` (떠나는 뷰 번호가 들어간다) | `processViewChangeMsg`, [viewchanger.go:449](SmartBFT/internal/bft/viewchanger.go#L449) | false | 저장 **후** 뷰 중단, `ViewData` 송신. 재시작 복원 경로(`restore=true`)에서는 다시 쓰지 않는다([viewchanger.go:441](SmartBFT/internal/bft/viewchanger.go#L441)) |
| `new_view` | `ViewMetadata{ViewId, LatestSequence}` | NewView 처리, [viewchanger.go:1348](SmartBFT/internal/bft/viewchanger.go#L1348); sync, [controller.go:829](SmartBFT/internal/bft/controller.go#L829) | false | in-flight prefix 를 커밋한 **뒤**, `ViewChanged` 호출 **전** |

`State.Save` 호출 지점은 포크 5곳, baseline 5곳으로 같고(baseline: [view.go:416](wt-baseline/internal/bft/view.go#L416), [view.go:513](wt-baseline/internal/bft/view.go#L513), [controller.go:675](wt-baseline/internal/bft/controller.go#L675), [viewchanger.go:446](wt-baseline/internal/bft/viewchanger.go#L446), [viewchanger.go:1214](wt-baseline/internal/bft/viewchanger.go#L1214)), 바뀐 것은 pre-prepare 레코드의 플래그 하나다(`true` → `seq == v.ProposalSequence`).

기록되지 **않는** 것(확인):

- 결정·전달 시점에는 아무 레코드도 쓰지 않는다. `tryDeliver` 는 `advanceLow()` 뒤 `Decider.Decide` 를 부를 뿐이다([view.go:1304](SmartBFT/internal/bft/view.go#L1304)). "어디까지 전달했는가"는 WAL 이 아니라 애플리케이션 체크포인트가 유일한 근거다.
- 다른 노드의 prepare, commit, 서명은 기록하지 않는다. 재시작한 노드는 정족수를 처음부터 다시 모은다.
- 창의 범위(low, W), 리더 토큰 수, 적응형 깊이 값은 기록하지 않는다.
- 뷰 체인지 중 in-flight prefix 를 커밋하는 임시 뷰는 `Phase: PREPARED` 로 시작하므로([viewchanger.go:1455](SmartBFT/internal/bft/viewchanger.go#L1455)) `stepPrepares` 의 저장을 거치지 않는다. 즉 이 경로에서 보내는 commit 서명은 **WAL 레코드 없이** 나간다. baseline 과 같은 동작이지만 W>1 에서는 prefix 길이만큼(최대 W개) 반복된다.

### 21.2 저장과 송신의 순서

확인된 순서는 다음과 같다.

1. `processProposal`: 검증 → `createPrepare` → `State.Save` (실패 시 panic) → 리더면 pre-prepare 방송 → 슬롯을 `slotProposed` 로. prepare 방송은 함수가 돌아온 뒤 `stepWindow` 가 `slot.lastBroadcastSent` 를 내보낼 때다.
2. `stepPrepares`: prepare Quorum−1 수집 → 서명 → `State.Save` → `slotPrepared`. commit 방송은 그 뒤다.
3. `PersistedState.Save` 안에서는 `InFlightData` 갱신(`storeProposal`/`storePrepared`)이 `WAL.Append` **앞**에 있다([state.go:53](SmartBFT/internal/bft/state.go#L53), Append 는 [state.go:68](SmartBFT/internal/bft/state.go#L68)). Append 가 실패하면 호출자가 panic 하므로 실해는 없지만, "메모리 상태는 디스크보다 앞서지 않는다"는 성질은 이 함수 안에서 성립하지 않는다. baseline 도 같다.

리더의 순서에 주의할 점이 하나 있다. 리더는 자기 pre-prepare 를 **자기 WAL 에 쓴 뒤에** 방송한다. 따라서 "방송된 pre-prepare 는 리더 WAL 에 있다"는 성립하고, 재시작한 리더가 같은 시퀀스에 다른 제안을 내는 일(자기 모순)은 복원된 슬롯이 막는다(§25 일정 S1).

### 21.3 잘라내기(truncation)를 일으키는 것

- 논리적 잘라내기: `truncateTo == true` 인 레코드가 쓰이면 그 레코드가 새 시작점이 된다. 포크에서 이 플래그가 true 가 되는 곳은 **pre-prepare 레코드가 `seq == low` 로 처리될 때 하나뿐**이다. commit, view_change, new_view 는 항상 false 다.
- 물리적 삭제: `pkg/wal` 은 파일이 64 MiB 를 넘어 다음 파일로 넘어갈 때에만, `truncateIndex` 보다 낮은 인덱스의 파일을 지운다(`deleteAndCreateFile`, [writeaheadlog.go:682](SmartBFT/pkg/wal/writeaheadlog.go#L682), `os.Remove` 는 [writeaheadlog.go:693](SmartBFT/pkg/wal/writeaheadlog.go#L693)). 읽을 때는 `ReadAll` 이 truncateTo 레코드를 만나면 앞의 항목을 버린다([writeaheadlog.go:568](SmartBFT/pkg/wal/writeaheadlog.go#L568)).
- 전달, 체크포인트 전진, sync 는 잘라내기를 일으키지 않는다.

### 21.4 W=1 과 W>1 의 차이

W=1: 창이 `[low, low+1)` 이므로 처리되는 pre-prepare 는 항상 `seq == low` 다. 플래그는 항상 true 이고 baseline 의 `Save(savedMsg, true)` 와 같다.

W>1: `seq == low` 가 되려면 **그 pre-prepare 를 처리하는 순간에 그보다 낮은 시퀀스가 전부 전달돼 있어야** 한다. 파이프라인이 실제로 동작하는 구간(창에 2개 이상 열려 있음)에서는 이 조건이 성립하지 않는다. 단위 테스트가 이를 그대로 보여 준다: `TestViewTruncatesAtLowestOpenSequence` "depth 3" 의 플래그 열은 `[true, false, false, true]` 이고, 네 번째 true 는 "창이 다시 비었을 때"에만 나온다([view_window_internal_test.go:851](SmartBFT/internal/bft/view_window_internal_test.go#L851)). 지속 부하에서 팔로워는 low 가 전달되기 전에 PP(low+1) 을 처리하는 것이 정상 동작이므로, **부하가 끊기지 않는 한 잘라내기 지점이 생기지 않는다.** 설계 문서 §12 ①은 이를 "상한 없음"으로 받아들이고 게이지 `wal_records_since_boundary` 만 추가했다([state.go:46](SmartBFT/internal/bft/state.go#L46)). 결과는 §심사자 지적 3번에서 다룬다.

### 21.5 "W=1 의 WAL 은 원본과 바이트 동일한가" — 근거의 등급

PR 문서는 "WAL 바이트 동일 (truncateTo 가 W=1 에서 항상 true, 레코드 형식 무변경)" 이라고 쓴다(`SmartBFT_Pipeline/docs/pr/feat-state-wal-window.md`). 이 주장의 근거를 등급별로 나누면 다음과 같다.

| 근거 | 종류 | 무엇을 보장하는가 |
|---|---|---|
| `SavedMessage` 정의 무변경 (proto diff) | 확인 | 레코드 형식 |
| `Save` 호출 지점 5곳과 그 순서가 같음 | 확인 | 레코드 종류와 순서(정상 경로) |
| `pkg/wal` 의 diff 는 `LatencyAppend` 측정과 `metrics.go` 뿐 | 확인 | 파일 형식, CRC, fsync |
| "W=1 이면 처리되는 슬롯이 항상 low" | **논증** | truncateTo 플래그 |
| `TestViewTruncatesAtLowestOpenSequence` "depth 1 always truncates" | 테스트 통과(보고) | 정상 경로 3개 시퀀스에서 플래그가 `[true,true,true]` |
| `TestMessageHistogramMatchesBaseline` ([message_histogram_test.go:56](SmartBFT/test/message_histogram_test.go#L56)) | 테스트 통과(보고) | **네트워크 메시지 종류별 개수의 범위**. WAL 은 보지 않는다 |

**baseline 과 포크의 WAL 파일 또는 레코드 열을 직접 비교하는 테스트는 없다**(`test/`, `internal/bft/` 에서 WAL 내용을 baseline 산출물과 대조하는 코드를 찾지 못했다). 따라서 "바이트 동일"은 구성상 그럴듯한 논증이지 검증된 사실이 아니다. 특히 뷰 체인지, sync, 재시작이 섞인 경로에서 W=1 의 레코드 열이 같은지는 **미확인**이다.

또한 "WAL 에 쓰는 것"이 같더라도 "WAL 에서 읽어 복원하는 것"은 W=1 에서도 baseline 과 다르다. 논문에서 "W=1 은 원본과 동일"이라고 쓰려면 아래 차이를 밝혀야 한다.

1. 체크포인트 이하의 pre-prepare 단독 레코드를 복원하지 않는다(설계 문서 "W=1 편차 4번", 의도된 수정).
2. pre-prepare 단독 레코드가 `checkpoint + 1` 보다 크면 오류다. baseline 의 `recoverProposed` 는 체크포인트와 비교하지 않았다([wt-baseline state.go:153](wt-baseline/internal/bft/state.go#L153)).
3. WAL 이 `view_change` 로 끝나면 baseline 은 아무것도 복원하지 않았지만 포크는 `InFlightData` 를 복원한다(`restoreInFlightBeforeViewChange`, [state.go:275](SmartBFT/internal/bft/state.go#L275)). 깊이와 무관하게 실행된다.
4. `validateRestored` 가 메타데이터나 commit 이 맞지 않는 레코드를 버린다([state.go:314](SmartBFT/internal/bft/state.go#L314)). baseline 에는 없다.
5. baseline 은 마지막 레코드(와 commit 일 때 그 앞 레코드)만 봤고, 포크는 마지막 경계 이후 전체를 접는다. `TestRestoreDepthOneMatchesBaseline` ([state_window_test.go:254](SmartBFT/internal/bft/state_window_test.go#L254)) 은 네 가지 모양(proposed, prepared, prepared and committed, new view last)과 오류 한 가지만 대조한다. 대조 대상도 baseline 코드를 실행한 결과가 아니라 테스트 작성자가 적은 기대값이다.

---

## 22. `RestoredCount` 로 복원된 슬롯이 `InFlightData` 에 등록되는 경로

결론부터: **`InFlightData` 등록은 `RestoredCount` 를 거치지 않는다.** 등록은 `Restore` 안에서 끝나고, `RestoredCount` 는 그 뒤 뷰가 슬롯을 만든 개수를 리더 토큰 계산용으로 돌려줄 뿐이다. 두 경로는 같은 `restored` 목록에서 갈라진다.

### 22.1 호출 경로 (확인)

1. `Consensus.Start` 가 빈 `InFlightData` 와 `PersistedState{Entries: WALInitialContent}` 를 만든다(`pkg/consensus/consensus.go` L140–146 부근). `Entries` 는 WAL 을 연 시점의 스냅숏이고, 그 뒤 `Save` 로 쓴 레코드는 여기에 들어가지 않는다.
2. `setViewAndSeq` 가 시작 뷰와 시퀀스를 정한다([consensus.go:529](SmartBFT/pkg/consensus/consensus.go#L529)). WAL 은 **마지막 레코드가 view_change 또는 new_view 일 때에만** 반영된다(`LoadViewChangeIfApplicable` [state.go:117](SmartBFT/internal/bft/state.go#L117), `LoadNewViewIfApplicable` [state.go:98](SmartBFT/internal/bft/state.go#L98)).
3. `Controller.Start` ([controller.go:1058](SmartBFT/internal/bft/controller.go#L1058)): `syncOnStart` 가 켜져 있으면 **먼저** `sync()` 를 돌리고([controller.go:1038](SmartBFT/internal/bft/controller.go#L1038)), 그 뒤 `startView` 를 부른다. `changeView` 를 거치지 않으므로 `clearAbove` 는 실행되지 않는다.
4. `startView` ([controller.go:420](SmartBFT/internal/bft/controller.go#L420)) → `ProposalMaker.NewProposer` ([util.go:426](SmartBFT/internal/bft/util.go#L426)) → `restoreOnceFromWAL.Do(State.Restore)` ([util.go:464](SmartBFT/internal/bft/util.go#L464)). 프로세스당 한 번만 실행되고, 오류는 `Panicf` 다.
5. `PersistedState.Restore` ([state.go:198](SmartBFT/internal/bft/state.go#L198)): `unmarshalAfterBoundary` → `foldSlots` → `filterInFlight` → `validateRestored` 를 통과한 슬롯마다 `storeProposal` → `InFlightData.StoreProposalAt` ([util.go:269](SmartBFT/internal/bft/util.go#L269)), commit 이 있으면 `storePrepared` → `StorePrepares` ([util.go:286](SmartBFT/internal/bft/util.go#L286)) 를 부른다([state.go:248](SmartBFT/internal/bft/state.go#L248) 이하). **여기가 등록 지점이다.**
6. 같은 함수가 `v.restored`, `v.restoredCount`, `v.Phase`, `v.Number`, `v.ProposalSequence`, `v.DecisionsInView` 를 가장 낮은 슬롯 기준으로 채운다([state.go:258](SmartBFT/internal/bft/state.go#L258) 부근).
7. `NewProposer` 로 돌아와 시퀀스와 뷰 번호를 덮어쓴다([util.go:471](SmartBFT/internal/bft/util.go#L471), [util.go:476](SmartBFT/internal/bft/util.go#L476)). 이때 `view.restored` 는 건드리지 않는다(§24.3).
8. `View.Start` → `setup()` 이 `v.restored` 를 슬롯으로 옮기고(`slotProposed`/`slotPrepared`, `lastBroadcastSent`, `mySig`, 리더면 `prePrepare`) `restoredCount` 를 확정한다([view.go:291](SmartBFT/internal/bft/view.go#L291)).
9. `startView` 가 `min(view.RestoredCount(), depth)` 를 읽어 토큰을 W−m 개 발급한다([controller.go:449](SmartBFT/internal/bft/controller.go#L449)).

뷰 체인저는 `ControllerStartedWG.Wait()` 로 컨트롤러 시작(= `Restore` 완료)을 기다린 뒤에야 `Restore` 채널을 처리한다([viewchanger.go:172](SmartBFT/internal/bft/viewchanger.go#L172), `Done` 은 [controller.go:1094](SmartBFT/internal/bft/controller.go#L1094)). 따라서 "뷰 체인저가 빈 `InFlightData` 로 `ViewData` 를 만든다"는 경합은 이 대기가 막는다(확인).

### 22.2 등록되지 않거나, 다르게 등록되거나, 늦게 등록되는 슬롯

| 경우 | 결과 | 근거 |
|---|---|---|
| `seq ≤ checkpoint` | 등록 안 됨(의도) | [state.go:423](SmartBFT/internal/bft/state.go#L423) |
| 경계(마지막 NV/VC) 이전의 모든 레코드 | 등록 안 됨(D1) | `unmarshalAfterBoundary`, [state.go:349](SmartBFT/internal/bft/state.go#L349) |
| 마지막 레코드가 `new_view` | 아무것도 등록 안 됨 | [state.go:220](SmartBFT/internal/bft/state.go#L220) |
| 마지막 레코드가 `view_change` | **`InFlightData` 에만** 등록. 뷰 슬롯 없음, `RestoredCount` = 0 | [state.go:275](SmartBFT/internal/bft/state.go#L275) |
| 뷰가 다른 슬롯, 그리고 그 뒤로 연속이 끊긴 슬롯 | 등록 안 됨(Warn) | [state.go:445](SmartBFT/internal/bft/state.go#L445)–465 |
| 제안 메타데이터의 뷰·시퀀스가 레코드와 다름 | 그 슬롯과 **그 뒤 전부** 등록 안 됨 | `validateRestored`, [state.go:314](SmartBFT/internal/bft/state.go#L314) |
| commit 의 뷰·시퀀스·다이제스트·서명자 ID 가 맞지 않음 | 제안은 등록되지만 **prepared 가 아닌 것으로** 등록 | 같은 함수 |
| 같은 시퀀스의 pre-prepare 가 두 번 있음 | 뒤의 것만 등록, 앞의 commit 은 사라짐 | `foldSlots` 가 `bySeq[seq]` 를 덮어씀, [state.go:375](SmartBFT/internal/bft/state.go#L375) |
| `SyncOnStart = true` | `sync()` 와 그 안의 `maybePruneInFlight` 가 **등록보다 먼저** 실행된다. 이 시점의 `InFlightData` 는 비어 있어 정리가 무의미하다. 등록은 sync 가 갱신한 체크포인트 기준으로 걸러진다 | [controller.go:1075](SmartBFT/internal/bft/controller.go#L1075)–1082, [controller.go:849](SmartBFT/internal/bft/controller.go#L849) |
| 재시작 경로에서 새 low 보다 높은 슬롯 | 등록된 채 남는다. 실행 중인 노드는 같은 상황에서 `changeView` → `clearAbove` 로 지운다 | [controller.go:492](SmartBFT/internal/bft/controller.go#L492) 와 3번 단계의 비교 |

마지막 두 행이 §24.3 의 반례 후보로 이어진다. "prepared 가 아닌 것으로 등록"과 "앞의 commit 이 사라짐"은 prepared 증거의 손실(amnesia)이므로, 도달 가능하다면 뷰 체인지의 S2 논증(prepared 증거는 다음 뷰에 보고된다)의 전제를 깬다. 도달 가능성은 **미확인**이다(정상 실행에서 그런 WAL 이 만들어지는 경로를 찾지 못했지만, 없다는 증명도 없다).

---

## 23. 복원된 제안과 prepare/commit 증거의 유효성 검사

### 23.1 실제로 하는 검사 (확인)

| 검사 | 위치 | 실패 시 |
|---|---|---|
| 레코드가 알려진 4종 중 하나인가 | `unmarshalAfterBoundary` [state.go:349](SmartBFT/internal/bft/state.go#L349) | 오류 → panic |
| commit 에 짝이 되는 pre-prepare 가 있는가 | `foldSlots` [state.go:375](SmartBFT/internal/bft/state.go#L375) | 오류 → panic |
| `seq ≤ C` 는 버림, `seq > C + W` 는 오류 | `filterInFlight` [state.go:423](SmartBFT/internal/bft/state.go#L423), [state.go:427](SmartBFT/internal/bft/state.go#L427) | 버림 / panic |
| 남은 슬롯이 한 뷰에 속하는가 | [state.go:439](SmartBFT/internal/bft/state.go#L439)–451 | 다른 뷰 슬롯 버림 |
| `C+1` 부터 연속인가 | [state.go:467](SmartBFT/internal/bft/state.go#L467)–473 | 오류 → panic (뷰 필터로 버린 뒤라면 잘라냄) |
| 제안 메타데이터의 `ViewId`, `LatestSequence` 가 레코드의 뷰·시퀀스와 같은가 | `validateRestored` [state.go:314](SmartBFT/internal/bft/state.go#L314) | 그 슬롯부터 버림 |
| commit 의 뷰·시퀀스가 pre-prepare 와 같은가, 다이제스트가 제안과 같은가(비어 있지 않을 때), 서명자 ID 가 나인가(`SelfID != 0` 일 때) | 같은 함수 | commit 만 버림 |
| 레코드 단위 무결성 | `pkg/wal` 의 CRC32C 체인 | 마지막 파일의 꼬리면 Repair, 아니면 열기 실패 |

### 23.2 하지 않는 검사 (확인)

- **서명 재검증 없음.** 복원된 commit 의 내 서명(`Signature.Value`, `Msg`)을 `Verifier` 로 다시 확인하지 않는다. `restoredSlot.mySig()` 가 레코드의 값을 그대로 슬롯에 넣고([state.go:170](SmartBFT/internal/bft/state.go#L170)), 뷰는 이를 그대로 다시 방송하고 결정의 서명 집합에 넣는다([view.go:1304](SmartBFT/internal/bft/view.go#L1304) 이하).
- **애플리케이션 재검증 없음.** `Verifier.VerifyProposal` 을 다시 부르지 않는다. 부르는 것은 요청 목록을 뽑는 `RequestsFromProposal` 뿐이다([state.go:248](SmartBFT/internal/bft/state.go#L248) 이하). 따라서 재시작 사이에 검증 시퀀스(구성, 멤버십)가 바뀌었어도 복원된 제안은 옛 기준으로 통과한 상태 그대로 창에 들어간다.
- 이전 결정의 commit 서명(`PrevCommitSignatures`), `VerificationSequence`, 블랙리스트 메타데이터를 다시 보지 않는다.
- `ProposedRecord.Prepare` 의 다이제스트가 제안의 다이제스트와 같은지 보지 않는다. commit 쪽에만 다이제스트 검사가 있다.
- pre-prepare 를 보낸 리더가 그 뷰의 리더였는지 보지 않는다.
- 복원된 슬롯의 뷰가 **컨트롤러가 지금 시작하려는 뷰 번호(`viewNum`)와 같은지 보지 않는다.** 뷰 필터의 기준은 WAL 안의 경계 또는 가장 낮은 슬롯의 뷰이지, 외부에서 알게 된 현재 뷰가 아니다(§24.3).
- 체크포인트 제안의 뷰(`ViewMetadata.ViewId`)와 복원 슬롯의 뷰를 비교하지 않는다.

### 23.3 평가

"로컬 WAL 은 내가 쓴 것이니 믿는다"는 baseline 과 같은 신뢰 모형이고, 그 자체로 비합리적이지는 않다(공격자가 로컬 디스크를 쓸 수 있으면 그 노드는 이미 비잔틴이다). 문제는 두 가지다.

1. 논문이 이 신뢰 가정을 **명시하지 않으면** 심사자는 "복원된 prepared 증거가 위조될 수 없다는 근거가 무엇인가"를 묻는다. 답은 "CRC 체인과 파일 시스템 권한"뿐이다.
2. `validateRestored` 는 방어적 검사인데, 검사에 걸렸을 때의 동작이 "조용히 버리고 계속"이다. commit 을 버리면 그 노드는 **이미 commit 을 보낸 시퀀스에 대해 prepared 가 아닌 것처럼** 행동한다. 손상된 WAL 로 계속 진행하는 것과 시작을 거부하는 것 중 어느 쪽이 안전한지에 대한 논증이 없다. 구조 오류(연속성, `C+W` 초과)는 panic 인데 증거 불일치는 Warn 인 비대칭도 설명이 없다.

---

## 24. NewView 경계 이전 상태의 오재사용 가능성

### 24.1 경계가 무엇이고 그 앞의 레코드는 어떻게 되는가 (확인)

- 경계 = `Entries` 안의 **마지막** `new_view` 또는 `view_change` 레코드. `unmarshalAfterBoundary` 가 앞에서부터 읽으면서 이 둘을 만날 때마다 모은 레코드를 비우고 경계 뷰를 갱신한다([state.go:349](SmartBFT/internal/bft/state.go#L349)). NV 면 경계 뷰 = `ViewId`, VC 면 경계 뷰 = `NextView`(떠나는 뷰).
- 경계 앞의 pre-prepare, commit 은 복원에 쓰이지 않는다. 파일에서 지워지는 것은 아니다(둘 다 truncateTo=false 다). 다음 truncating pre-prepare 가 쓰일 때까지 디스크에 남아 재시작마다 다시 읽힌다.
- 마지막 레코드가 NV 면 복원 없음. 마지막 레코드가 VC 면 그 앞 구간(직전 경계 이후)의 슬롯 중 떠나는 뷰의 것만 `InFlightData` 로 복원한다. 이 동작은 설계 문서 `design-state-wal-window.md` §5 ("마지막이 NV/VC 면 복원 없음")와 **다르다.** 코드는 이후 커밋(`8f0da591`, feat 6 연계)으로 바뀌었고 feat 5 설계 문서는 갱신되지 않았다.
- 경계 뒤 슬롯은 경계 뷰와 같아야 한다. 다르면 버린다.

경계가 **있는** WAL 에서는 이 처리가 "앞 뷰의 레코드를 새 뷰의 슬롯으로 되살리는" 경로를 막는다. 단위 테스트 `TestRestoreFoldsWindow` 의 NV/VC 행과 `TestRestoreAfterViewChangeRecordKeepsPrefixInFlight` 의 네 번째 경우가 이를 다룬다([state_window_test.go:120](SmartBFT/internal/bft/state_window_test.go#L120), [state_window_test.go:310](SmartBFT/internal/bft/state_window_test.go#L310)).

### 24.2 원본에서 재현된 stale pre-prepare 복원 결함: 고쳐졌다

- 결함: baseline 의 `recoverProposed` 가 체크포인트와 비교하지 않아, WAL 이 `[PP(1)]` 이고 체크포인트가 2 인 노드가 재시작하면 seq 1 의 제안을 PROPOSED 로 되살린다. 그 노드는 seq 3, 4 를 합의로 결정하지 못하고 sync 로만 따라온다. 안전성 위반은 아니다. 재현 기록은 `SmartBFT_Pipeline/results/2026-11-04-baseline-stale-restore/README.md`, upstream 보고는 hyperledger/SmartBFT#752.
- 포크: `filterInFlight` 의 `seq ≤ checkpoint` 필터가 깊이와 무관하게 이 레코드를 버린다([state.go:423](SmartBFT/internal/bft/state.go#L423)). 단위 테스트 `TestRestoreFoldsWindow` "a stale pre-prepare below the checkpoint is dropped", 통합 테스트 `TestPipelineRestartAfterDeliveryStartsClean` ([pipeline_window_test.go:443](SmartBFT/test/pipeline_window_test.go#L443)).
- 판정: **수정됨**(계승이나 문서화만이 아니다). 다만 baseline 재현 테스트(`stale_restore_repro_test.go.txt`)를 포크에 넣어 "포크에서는 재현되지 않는다"를 직접 보인 기록은 찾지 못했다. 같은 일정의 포크 쪽 통합 테스트 유무는 **미확인**이다.

### 24.3 남아 있는 것: 체크포인트 위에 있는 다른 뷰의 pre-prepare — 반례 가능성 있음(라이브니스, D1 위반)

체크포인트 필터는 "이미 전달된 시퀀스"만 걸러낸다. **뷰가 바뀌었지만 그 사실이 WAL 에 경계로 남지 않은** 경우는 걸러내지 못한다. W>1 에서는 한 노드가 체크포인트보다 최대 W 만큼 앞선 pre-prepare 를 들고 있으므로 이 경우가 W=1 보다 넓다.

일정 (N=4, W=3, 뷰 v 의 리더는 노드 1, 대상은 노드 4):

1. 노드 4 가 뷰 v 에서 PP(n), PP(n+1), PP(n+2) 를 처리한다. WAL = `[PP(n) T, PP(n+1), PP(n+2)]`, 체크포인트 n−1. 노드 4 는 prepare/commit 을 받지 못해 아무것도 결정하지 못한다.
2. 노드 4 가 멈춘다.
3. 노드 1–3 은 n, n+1 을 뷰 v 에서 결정한다. n+2 는 뷰 v 에서 prepared 되지 않은 채 뷰 v+1 로 넘어간다(리더 하트비트 정지 등). 뷰 v+1 의 리더는 n+2 에 **다른 제안**을 낸다(메타데이터의 뷰가 다르므로 다이제스트가 다르다). 아직 n+2 는 결정되지 않았다고 하자. (변형: n, n+1 자체가 뷰 v+1 에서 결정된 경우에도 아래 결과는 같다. 그때는 sync 가 최신 결정의 뷰에서 v+1 을 얻고 `new_view` 레코드는 쓰지 않는다.)
4. 노드 4 가 `SyncOnStart = true` 로 재시작한다.
   - `setViewAndSeq`: 마지막 레코드가 pre-prepare 이므로 WAL 은 무시되고 앱 메타데이터에서 뷰 v, seq n−1 을 얻는다.
   - `sync()`: 최신 결정 n+1 을 받아 `Checkpoint.Set`, 새 시퀀스 n+2. 최신 결정의 뷰가 v 이면 `fetchState` 응답(뷰 v+1, seq n+2)으로 `new_view` 레코드를 **파일에** 쓰고([controller.go:829](SmartBFT/internal/bft/controller.go#L829)) 뷰 v+1 을 돌려준다. 이 레코드는 `ps.Entries`(열 때의 스냅숏)에는 없다. 따라서 이번 기동의 `Restore` 는 경계를 보지 못한다(다음 재시작에서는 이 NV 가 경계가 되어 문제의 슬롯이 버려진다. 즉 증상은 재시작 한 번에 한정된다).
   - `startView(n+2)` → `NewProposer(leader(v+1), n+2, v+1, …)` → `Restore`: 경계 없음. `filterInFlight` 가 n, n+1 을 버리고 n+2 를 남긴다(`n+2 = C+1`, 통과). 뷰 = 가장 낮은 슬롯의 뷰 = v. `validateRestored` 통과. `v.Number = v`.
   - `NewProposer` 가 `viewNum (v+1) > view.Number (v)` 이므로 **`view.Number = v+1` 로 덮어쓴다. `view.restored` 는 그대로다**([util.go:476](SmartBFT/internal/bft/util.go#L476)).
5. 결과: 뷰 v+1 의 `View` 가 뷰 v 의 제안을 seq n+2 슬롯에 `slotProposed` 로 들고 시작한다.
   - 새 리더의 PP(n+2) 는 `storePrePrepare` 가 버린다("Got a pre-prepare for current sequence without processing previous one", [view.go:651](SmartBFT/internal/bft/view.go#L651)).
   - 노드 4 는 뷰 v 번호가 찍힌 옛 prepare 를 다시 방송한다. 받는 쪽은 뷰 불일치로 무시한다([view.go:404](SmartBFT/internal/bft/view.go#L404)).
   - 노드 4 는 n+2 를 합의로 결정하지 못한다. 리더 하트비트의 시퀀스가 앞서 나가면 sync 로 따라온다. #752 와 같은 증상이다.
   - `InFlightData` 에는 (n+2, 뷰 v 제안)이 남는다. 실행 중인 노드라면 뷰 v+1 로 들어갈 때 `changeView` → `clearAbove` 가 새 low 위의 것을 지우지만, 재시작 경로는 `changeView` 를 거치지 않는다. 노드 4 가 PP(n+3) 까지 들고 있었다면(W≥4) low 위의 항목도 남아, **D1("버려진 뷰의 접미사는 in-flight 로 보고하지 않는다")이 재시작 경로에서 성립하지 않는다.** 다음 뷰 체인지에서 `getInFlightEntries` 는 뷰를 보지 않고 `C+1` 부터 연속인 항목을 보고한다([viewchanger.go:558](SmartBFT/internal/bft/viewchanger.go#L558)).

평가:

- 안전성 위반까지 이어지는 일정은 만들지 못했다. 옛 제안과 새 제안은 다이제스트가 달라 정족수가 섞이지 않는다. 다만 "정직한 노드 하나가 버려진 뷰의 제안을 다음 뷰 체인지에 in-flight(경우에 따라 prepared)로 보고한다"가 feat 6 의 `CheckInFlightPrefix` 논증에서 허용되는 입력인지는 이 검토 범위 밖이다. **미확인**으로 남기고 뷰 체인지 검토(03)와 맞춰 봐야 한다.
- 이 경로는 baseline 에도 있다(`recoverProposed` + 같은 `NewProposer` 덮어쓰기). 따라서 **계승**이다. 그러나 포크는 #752 를 "복원이 stale 제안을 되살리는 결함"으로 규정해 고쳤다고 주장하므로, 같은 계열의 나머지 절반이 남아 있다는 점은 스스로 밝혀야 한다.
- 고치는 방법은 단순해 보인다: `Restore` 에 시작 뷰 번호를 넘겨 `slot.view < viewNum` 인 슬롯을 버리거나, `NewProposer` 가 뷰 번호를 덮어쓸 때 `view.restored` 와 `InFlightData` 의 해당 항목을 비운다. 실행 검증 없이 제안하는 것이므로 채택 전 테스트가 필요하다.
- 테스트: W>1 의 재시작 테스트는 **전부 `RestartSync(false)`** 다(§25.2). 이 일정은 `SyncOnStart = true` 에서만 생기므로 현재 테스트로는 걸리지 않는다. 재현하지 않았으므로 "반례 가능성 있음"으로 둔다.

### 24.4 그 밖의 경계 관련 의문

| 항목 | 내용 | 판정 |
|---|---|---|
| NV 뒤에 새 뷰의 pre-prepare 가 있고 새 뷰에서 아무것도 전달되지 않은 채 재시작 | `setViewAndSeq` 는 마지막 레코드가 NV 가 아니므로 앱 메타데이터의 옛 뷰 v 로 컨트롤러를 시작한다. `Restore` 는 `View.Number = v'` 로 올리지만 `LeaderID` 는 컨트롤러가 뷰 v 기준으로 넘긴 값이다. 뷰 번호와 리더가 어긋난 `View` 가 생길 수 있다. baseline 에도 있는 구조이고, W>1 에서는 NV 뒤에 쌓이는 pre-prepare 가 더 많다 | **미확인**(실행 필요). `TestRestartKeepsViewAndInFlightProposal` 은 뷰 0 만 다룬다([wal_truncation_test.go:160](SmartBFT/test/wal_truncation_test.go#L160)) |
| sync 가 쓰는 NV 레코드가 prepared 슬롯의 증거를 지움 | 노드가 (v, n+1) 에 commit 을 보낸 뒤 sync 로 뷰 v+1, seq n+1 을 알게 되면 NV 가 경계가 되어 재시작 뒤 그 증거가 사라진다. 실행 중에는 `clearAbove(n+1)` 이 **n+1 항목을 남긴다.** 재시작 전후로 보고 내용이 달라진다 | baseline 도 NV 뒤에는 복원하지 않으므로 계승. 안전성 영향은 뷰 체인지 논증에 달림, **미확인** |
| VC 레코드 뒤에 pre-prepare 가 오고 그 뷰가 `VC.NextView` 와 다름 | 뷰 필터가 버린다(Warn). prepared 였다면 증거 손실 | 그런 WAL 이 생기는 경로를 찾지 못함, **미확인** |
| 경계 앞 레코드의 누적 | NV/VC 는 잘라내기 지점이 아니므로 뷰 체인지가 반복되면 죽은 레코드가 쌓인다 | 확인. §심사자 지적 3번 |

---

## 25. 반복 크래시·재시작에서의 합의 안전성

### 25.1 안전성이 기대는 논증 (증명이 아니다)

코드에서 읽히는 논증은 원본과 같다: (a) prepare 나 commit 을 보내기 전에 해당 레코드가 fsync 된다, (b) 재시작한 노드는 그 레코드에서 슬롯을 되살려 같은 뷰의 같은 시퀀스에 다른 pre-prepare 를 받지 않는다, (c) 뷰가 바뀌면 `InFlightData` 가 prepared 증거를 `ViewData` 로 보고한다, (d) 이미 전달된 시퀀스는 체크포인트가 대신 말한다. 포크가 여기에 더한 것은 "(b), (c) 를 슬롯 W 개에 대해 동시에" 와 "잘라내기 지점이 드물어도 (d) 가 메운다" 이다.

이 논증을 문서로 적은 곳은 설계 문서 §4, §5, §8 과 코드 주석([view.go:806](SmartBFT/internal/bft/view.go#L806) 부근)이고, 형식 증명이나 모델 검사는 없다. "truncation 규칙과 체크포인트 필터는 한 쌍" 이라는 핵심 불변식도 주석으로만 주장된다.

### 25.2 테스트가 실제로 다루는 것

W>1 에서 in-flight 슬롯을 들고 재시작하는 통합 테스트(전부 N=4, W=3, 재시작 노드 1개, 재시작 1회, `RestartSync(false)`, 정상 종료 후 재기동):

| 테스트 | 위치 | 상황 |
|---|---|---|
| `TestPipelineRestartRestoresInFlight` | [pipeline_window_test.go:342](SmartBFT/test/pipeline_window_test.go#L342) | 팔로워, PROPOSED 2개 |
| `TestPipelineLeaderRestartWithInFlight` | [pipeline_window_test.go:401](SmartBFT/test/pipeline_window_test.go#L401) | 리더, PREPARED 2개, 토큰 1 |
| `TestPipelineRestartAfterDeliveryStartsClean` | [pipeline_window_test.go:443](SmartBFT/test/pipeline_window_test.go#L443) | 리더, 전달 직후, 체크포인트 필터 |
| `TestPipelineChainedLeaderRestart` | [pipeline_chained_test.go:93](SmartBFT/test/pipeline_chained_test.go#L93) | 체인형 앱의 리더, 2개 |
| `TestPipelineRestartThenViewChangeCarriesRestored` | [pipeline_viewchange_test.go:283](SmartBFT/test/pipeline_viewchange_test.go#L283) | 재시작 직후 뷰 체인지 |
| `TestRestartDuringViewChangeReportsPrefix` | [pipeline_viewchange_test.go:311](SmartBFT/test/pipeline_viewchange_test.go#L311) | WAL 이 VC 로 끝남, PREPARED 3개 |

W=1: `TestPipelineConfigSurvivesRestart` ([pipeline_config_test.go:14](SmartBFT/test/pipeline_config_test.go#L14)), `TestRestartKeepsViewAndInFlightProposal` 과 `TestRestartingNodeThatDoesNotProposeDoesNotGrowWAL` (`test/wal_truncation_test.go`), 그리고 `test/basic_test.go` 의 기존 재시작 테스트들(`TestRestartFollowers`, `TestRestartAfterViewChangeAndRestoreNewView`, `TestLeaderProposeAfterRestartWithoutSync`, `TestNodeCommitTheRestPrepareAndCommittedNodeCrashesThenRecovers` 등). 기본 설정의 `PipelineDepthMax` 는 1 이다.

단위 테스트: `TestRestoreFoldsWindow`, `TestRestoreErrors`, `TestRestoreDepthOneMatchesBaseline`, `TestRestoreAfterViewChangeRecordKeepsPrefixInFlight`, `TestRestoreRejectsMismatchedCommit` (`internal/bft/state_window_test.go`), `TestViewTruncatesAtLowestOpenSequence`, `TestViewStartsFromRestoredSlots` (`view_window_internal_test.go`), `TestControllerTokensAfterRestore` (`controller_window_internal_test.go`). 이들은 손으로 만든 `Entries` 배열을 `Restore` 에 넣는 테스트이고 실제 `pkg/wal` 파일을 거치지 않는다.

테스트 하네스의 "재시작"은 `Consensus.Stop()` → `Setup()` → `Start()` 다([test_app.go:163](SmartBFT/test/test_app.go#L163)). 프로세스는 죽지 않고, 앱의 원장과 메타데이터(`latestMD`, `lastRecord`)는 메모리에 그대로 남는다. 따라서 **임의 지점에서의 강제 종료, 찢어진 꼬리 레코드, 앱 쪽 내구성 손실은 어떤 통합 테스트로도 실행되지 않는다.**

Fabric 측정(`results/2026-12-03-fabric-first`, `2026-12-04-fabric-second`)에는 W=4 에서 `docker kill` 뒤 재시작하는 셀이 있다. 실제 프로세스 강제 종료라는 점에서 유일한 사례지만, 목적이 재합류 시간 측정이고 복원된 슬롯 수나 복원 뒤 원장 일치를 검사 항목으로 삼았는지는 **미확인**이다. 복구 정확성 테스트로 셀 수는 없다.

### 25.3 다루지 않는 것

- W>1 에서 같은 노드의 **반복 재시작**(복원 → 일부 진행 → 다시 크래시). `restoreOnceFromWAL` 은 프로세스당 한 번이라 두 번째 재시작은 "복원된 슬롯 + 그 뒤에 쓴 레코드"가 섞인 WAL 을 읽는다. 이 모양의 WAL 을 넣는 테스트를 찾지 못했다.
- W>1 에서 **둘 이상의 노드가 동시에** in-flight 슬롯을 들고 재시작. f(=1) 개 초과, 전원 재시작 포함.
- W>1 에서 `SyncOnStart = true` 재시작(운영 기본에 가까운 설정). §24.3 의 일정이 여기에 속한다.
- W > 3, N > 4.
- NewView 처리 중 prefix 를 j/m 개 커밋한 시점의 크래시(통합).
- 재시작 사이에 W 를 줄인 경우(통합). 단위 테스트는 오류 문자열만 본다.
- 실제 파일 WAL 에 여러 슬롯이 든 상태에서의 torn tail 과 Repair.
- 재시작 사이의 재구성(검증 시퀀스 변경).

### 25.4 크래시 일정별 판정

| # | 일정 | 막는 코드 경로 또는 결과 | 판정 |
|---|---|---|---|
| S1 | PP 레코드 Append 뒤, prepare(리더는 pre-prepare) 송신 전 크래시 | 슬롯이 `slotProposed` 로 복원되고 `run()` 의 첫 `doPhase` → `stepWindow` 가 저장된 prepare 를 다시 방송한다. 복원된 리더는 저장된 pre-prepare 를 다시 방송한다(W>1 의 `resendPrePrepares` 만; W=1 은 baseline 과 같이 재방송 없음). 다른 pre-prepare 는 `storePrePrepare` 가 버린다([view.go:651](SmartBFT/internal/bft/view.go#L651)) | 방어됨. 단위 `TestViewStartsFromRestoredSlots`, 통합은 정상 종료만 |
| S2 | commit 레코드 Append 뒤, commit 송신 전 크래시 | `slotPrepared` 로 복원, 저장된 commit(서명 포함)을 다시 방송 | 방어됨(같은 근거) |
| S3 | Append 도중 크래시(찢어진 꼬리) | `ReadAll` 이 마지막 파일의 오류를 `io.ErrUnexpectedEOF` 로 돌려주고([writeaheadlog.go:598](SmartBFT/pkg/wal/writeaheadlog.go#L598)) `InitializeAndReadAll` 이 `Repair` 로 마지막 정상 레코드 뒤를 자른다([writeaheadlog.go:301](SmartBFT/pkg/wal/writeaheadlog.go#L301)). 송신이 Save 뒤이므로 잃은 레코드의 표는 나간 적이 없다 | 논증상 방어됨. 여러 슬롯이 든 WAL 로는 **실행된 적 없음** |
| S4 | low 전달 뒤, 다음 truncating PP 전 크래시 | 체크포인트 필터가 전달된 시퀀스의 레코드를 버린다 | 방어됨. `TestPipelineRestartAfterDeliveryStartsClean`. **전제: 앱 체크포인트가 내구적이다** |
| S5 | `advanceLow()` 뒤, `Deliver` 완료 전 크래시 | 체크포인트는 low−1, WAL 에 PP(low)+C(low). `slotPrepared` 로 복원되어 commit 을 다시 보내고, 이미 전달한 노드가 `handlePrevSeqMessage` 로 자기 commit 을 돌려준다([view.go:1148](SmartBFT/internal/bft/view.go#L1148)) | 안전. 단, 응답은 상대 노드의 **메모리 슬롯**에서 나온다. 상대도 재시작했다면 응답이 없고 sync 로만 따라온다(라이브니스) |
| S6 | 앱이 전달된 블록을 잃음(앱 내구성 < WAL 내구성), `SyncOnStart=false` | WAL 은 `[PP(k) T, …]`, 체크포인트 < k−1 → `kept[0].seq != checkpoint+1` 또는 `> C+W` → `Restore` 오류 → `Panicf` ([util.go:467](SmartBFT/internal/bft/util.go#L467)). **노드가 뜨지 않는다.** baseline 의 `recoverProposed` 는 같은 상황에서 시작했다 | 반례 가능성 있음(가용성). Fabric 의 블록 기록 내구성과 `SyncOnStart` 기본값은 **미확인** |
| S7 | W 를 줄여 재시작 | `seq > C+W` 오류 → panic. 오류 문구가 조치를 안내한다 | 의도된 거부. 운영 절차(먼저 창을 비우는 방법)는 문서화되지 않음 |
| S8 | 뷰가 바뀐 뒤 `SyncOnStart=true` 재시작, 체크포인트 위에 옛 뷰의 PP | §24.3 | **반례 가능성 있음**(라이브니스, D1 불일치). 계승 |
| S9 | VC 레코드 뒤, `ViewData` 송신 전후 크래시 | `setViewAndSeq` 가 `Restore` 채널을 채우고, `restoreInFlightBeforeViewChange` 가 `InFlightData` 를 복원해 `ViewData` 를 다시 만든다 | 방어됨. `TestRestartDuringViewChangeReportsPrefix` (정상 종료) |
| S10 | NewView 처리 중 prefix j/m 개 전달 뒤, NV 레코드 전 크래시 | WAL 은 VC 로 끝난다. 전달된 j 개는 체크포인트 필터가 버리고 나머지를 `InFlightData` 로 복원, 뷰 체인지를 다시 시작한다. 이 구간에서 보낸 commit 은 WAL 레코드가 없다(§21.1) | 단위 테스트 한 경우("the delivered one is dropped")뿐. 통합 **미실행**. 재시작 뒤 새 리더가 NewView 를 다시 보내 주는지에 달린 라이브니스는 **미확인** |
| S11 | NV 레코드 직후 크래시 | 마지막 레코드가 NV → 복원 없음, `setViewAndSeq` 가 NV 의 뷰·시퀀스를 쓴다 | baseline 과 같음. W=1 테스트 `TestRestartAfterViewChangeAndRestoreNewView` |
| S12 | 반복 재시작: 복원 → PP(low+2) 추가 처리 → 크래시 | 두 번째 WAL = `[PP(low) T, PP(low+1), PP(low+2)]` 로 연속이고 같은 뷰이므로 `foldSlots`/`filterInFlight` 를 통과할 것으로 **읽힌다.** 복원된 슬롯은 다시 Save 되지 않는다 | 논증상 문제없음. **테스트 없음** |
| S13 | 여러 노드(>f) 동시 재시작, 서로 다른 단계의 in-flight | 각 노드가 자기 WAL 로 S1/S2 를 따르면 commit 을 보낸 노드는 전부 PREPARED 로 돌아와 같은 다이제스트로 정족수를 다시 모은다. `handlePrevSeqMessage` 응답이 없어 일부는 sync 로 따라올 수 있다 | 논증상 안전. **테스트 없음** |
| S14 | 같은 뷰·같은 시퀀스의 PP 를 두 번 처리(크래시 없이 뷰 인스턴스가 교체된 뒤) | 아래 §25.5 | **미확인**(계승, 중요도 높음) |

### 25.5 불변식 "뷰·시퀀스당 pre-prepare 하나"가 지켜지는 범위 — 미확인

`storePrePrepare` 의 "첫 pre-prepare 가 이긴다"는 **`View` 인스턴스 하나의 수명 안에서만** 성립한다. 인스턴스가 바뀌는 경우는 두 가지다.

- 프로세스 재시작: `Restore` 가 슬롯을 되살리므로 유지된다(S1).
- 실행 중 같은 뷰·같은 시퀀스에서 `View` 가 교체: `restoreOnceFromWAL` 은 이미 소진됐으므로 새 `View` 는 **빈 슬롯**으로 시작한다. 경로는 코드상 존재한다. 리더가 더 높은 뷰 번호의 메시지를 보내면 팔로워는 `Complain`, `Sync`, `v.stop()` 을 한다([view.go:404](SmartBFT/internal/bft/view.go#L404)–416). sync 가 새 결정 없이 돌아오면 컨트롤러는 같은 뷰·같은 시퀀스로 `changeView` 를 부르고([controller.go:636](SmartBFT/internal/bft/controller.go#L636)–649), 뷰가 멈춰 있으므로 조기 반환 조건을 통과해 새 `View` 를 만든다([controller.go:466](SmartBFT/internal/bft/controller.go#L466)).

이 뒤 리더가 같은 시퀀스에 다른 pre-prepare 를 보내면, 새 `View` 는 이를 처리하고 두 번째 prepare 를 보낼 것으로 읽힌다. `Save` → `StoreProposalAt` 은 `InFlightData` 항목을 새 제안으로 바꾸고 prepared 를 false 로 되돌린다([util.go:269](SmartBFT/internal/bft/util.go#L269)). 그 상태에서 크래시가 나면 `foldSlots` 는 뒤의 pre-prepare 만 남긴다.

정직한 노드가 같은 (뷰, 시퀀스)에 두 prepare 를 내는 것은 PBFT 계열 안전성 논증의 전제를 깨는 동작이다. baseline 의 같은 위치([wt-baseline view.go:205](wt-baseline/internal/bft/view.go#L205)–217, [wt-baseline controller.go:386](wt-baseline/internal/bft/controller.go#L386))가 같은 구조이므로 포크가 만든 문제는 아니고, 엄밀히는 WAL 복구가 아니라 실행 중 상태 인계의 문제다. 그러나 (1) W>1 에서는 한 번의 교체로 잊는 슬롯이 최대 W 개이고, (2) 논문이 "안전성은 원본과 같다"고 주장하려면 원본의 이 성질이 무엇에 의해 지켜지는지 알아야 한다. 검토자는 이를 막는 코드를 찾지 못했지만 **실행으로 확인하지 않았다.** 다른 방어(예: 뷰 번호가 틀린 메시지의 서명·형식 검사, sync 결과에 따른 분기)가 있을 수 있다. 판정은 미확인이고, 테스트로 확인할 가치가 있다.

### 25.6 `pkg/wal` 의 내구성 가정

- 레코드마다 `logFile.Sync()` 를 부른다([writeaheadlog.go:481](SmartBFT/pkg/wal/writeaheadlog.go#L481)). 그룹 커밋은 없고 `Append` 는 뮤텍스로 직렬화된다([writeaheadlog.go:410](SmartBFT/pkg/wal/writeaheadlog.go#L410)). 포크가 바꾼 것은 지연 측정뿐이다.
- CRC32C 체인으로 레코드 순서와 무결성을 본다. 꼬리 손상만 Repair 하고, 뒤에 읽을 수 있는 레코드가 이어지면 거부한다(`isTornTail`, `pkg/wal/util.go` L411).
- **디렉터리 fsync 가 없다.** `dirFile` 을 열어 두지만([writeaheadlog.go:175](SmartBFT/pkg/wal/writeaheadlog.go#L175), [writeaheadlog.go:254](SmartBFT/pkg/wal/writeaheadlog.go#L254)) `Sync()` 하는 곳이 없다. 새 파일 생성과 옛 파일 삭제의 디렉터리 항목이 전원 손실 뒤에 남는다는 보장은 파일 시스템에 달려 있다. baseline 과 같다.
- `fsync` 가 실제로 매체까지 내려가는지는 플랫폼에 달려 있다(macOS 의 `F_FULLFSYNC`, Docker Desktop 의 가상 디스크). Fabric 측정이 Docker 위에서 이뤄졌으므로 그 수치의 fsync 비용이 실제 디스크를 대표하는지는 **미확인**이다.
- 앱 체크포인트의 내구성은 라이브러리 밖의 가정이다. 포크의 체크포인트 필터는 이 가정에 baseline 보다 **더 강하게** 의존한다(S6).

### 25.7 답

"여러 시퀀스가 진행 중일 때 반복 크래시·재시작에서 안전성이 유지되는가"에 대한 현재의 정직한 답은 다음과 같다. **쓰기 선행 순서와 슬롯 복원에 근거한 논증은 성립해 보이고, 이를 깨는 안전성 반례는 찾지 못했다. 그러나 이를 뒷받침하는 실행 증거는 W=3, N=4, 노드 1개, 1회, 정상 종료 재시작뿐이고, 반복·동시·강제 종료·`SyncOnStart=true` 는 전부 비어 있다.** "테스트를 통과한다"와 "안전하다" 사이의 간격이 이 영역에서 가장 넓다.

---

## 26. 원본 대비 신규 설계와 유지된 부분

| 구성 요소 | 원본 (baseline 32a628d6) | 포크 (69c93043) | 구분 |
|---|---|---|---|
| WAL 레코드 형식 (`SavedMessage` 4종) | — | 같음 | 유지 |
| `Save` 호출 지점과 송신 대비 순서 | 5곳 | 같은 5곳 | 유지 |
| pre-prepare 레코드의 truncateTo | 항상 true | `seq == low` | **신규** (한 줄, 그러나 결과가 큼) |
| commit / NV / VC 의 truncateTo = false | — | 같음 | 유지 |
| `pkg/wal` (파일 형식, CRC, fsync, 파일 전환, Repair) | — | 지연 측정만 추가 | 유지 |
| `Restore` 의 입력 범위 | 마지막 레코드(+ commit 이면 그 앞) | 마지막 NV/VC 경계 이후 전체 | **신규** |
| 시퀀스별 접기 (`foldSlots`) | 없음 | 있음 | **신규** |
| 체크포인트 필터 `seq ≤ C` | commit 레코드일 때만 비교 | 모든 슬롯 | **신규** (stale PP 수정 포함) |
| 상한 검사 `seq > C + W` → 오류 | `seq > C+1` 을 commit 일 때만 | 모든 슬롯, W 반영 | **신규** |
| 뷰 필터, 연속성 검사 | 없음 | 있음 | **신규** |
| `validateRestored` (메타데이터, commit 일치) | 없음 | 있음 | **신규** (feat 6 연계) |
| 서명·제안 재검증 | 없음 | 없음 | 유지 (둘 다 안 함) |
| 마지막 레코드가 NV → 복원 없음 | — | 같음 | 유지 |
| 마지막 레코드가 VC | 복원 없음 | `InFlightData` 만 복원 | **신규** (feat 6 연계) |
| `LoadNewViewIfApplicable` / `LoadViewChangeIfApplicable` (마지막 레코드만) | — | 같음 | 유지 |
| `setViewAndSeq` | — | 같음 | 유지 |
| `restoreOnceFromWAL` (프로세스당 1회), 오류 시 panic | — | 같음 | 유지 |
| `NewProposer` 의 시퀀스·뷰 덮어쓰기 | — | 같음 (`restored` 를 비우지 않음) | 유지 (§24.3 의 원인) |
| 뷰로의 인계 | 단일 `inFlightProposal` 과 `Phase` | `restored []*restoredSlot` → 슬롯 W 개 | **신규** |
| `RestoredCount` 와 리더 토큰 W−m | 없음 | 있음 | **신규** |
| 복원된 리더의 pre-prepare 재방송 | 없음 | W>1 에서 있음 | **신규** |
| `InFlightData` | 단일 항목 | 시퀀스 키 맵, `clearAbove` / `clearUpTo` / `pruneDelivered` | **신규** |
| 복원 시 `InFlightData` 등록 | `Restore` 안에서 1개 | `Restore` 안에서 m 개 | 구조 유지, 개수 확장 |
| 결정·전달 시 WAL 레코드 | 없음 | 없음 | 유지 |
| 뷰 체인지 중 in-flight 커밋의 commit 을 WAL 없이 송신 | — | 같음, prefix 길이만큼 반복 | 유지 (노출 확대) |
| `wal_records_since_boundary` 게이지 | 없음 | 있음 | **신규** (관측만) |
| WAL 크기 상한, 그룹 커밋, 전용 창 레코드 | 없음 | 없음 | 미설계 |

요약: **새로 설계된 것은 `Restore` 의 읽기 쪽(경계 탐색, 접기, 필터 넷, 다중 슬롯 인계)과 잘라내기 플래그 한 줄이다. 쓰기 쪽 프로토콜, 파일 계층, 시작 뷰 결정, 뷰 번호 덮어쓰기는 원본 그대로다.** 논문의 기여로 쓸 수 있는 것은 "레코드 형식을 바꾸지 않고 잘라내기 규칙과 체크포인트 필터의 쌍으로 다중 슬롯 복구를 얻었다"이고, 이 주장의 약점은 그 쌍의 정당성이 논증뿐이라는 점과 잘라내기가 사실상 일어나지 않는다는 점이다.

---

## 심사자 관점의 지적

### 1. 복구 안전성의 근거가 논증과 "정상 종료 후 재기동" 테스트뿐이다

W>1 의 복구 통합 테스트 6개는 전부 N=4, W=3, 노드 1개, 1회, `RestartSync(false)`, 그리고 프로세스를 죽이지 않는 재시작이다(§25.2). 반복 재시작, 동시 재시작, f 초과, 강제 종료, torn tail, `SyncOnStart=true`, W>3 는 실행된 적이 없다. 논문에서 "크래시 복구가 안전하다"고 쓰면 심사자는 장애 주입 결과(임의 지점 SIGKILL 을 수백 회 반복하고 원장 일치를 검사)를 요구할 것이다. 최소한 §25.4 의 S3, S8, S10, S12, S13 은 테스트가 필요하다.

### 2. 뷰가 바뀐 뒤의 stale 복원이 남아 있다 (§24.3)

포크는 #752 를 고쳤다고 주장하지만 같은 계열의 "체크포인트 위, 다른 뷰" 경우는 그대로이고, W>1 에서 한 노드가 앞서 들고 있는 pre-prepare 가 많아져 도달 범위가 넓어졌다. 더 나쁜 점은 재시작 경로가 `clearAbove` 를 거치지 않아, 포크 자신이 세운 규칙 D1 이 재시작 뒤에는 성립하지 않는다는 것이다. 실행으로 확인하지 않았으므로 "반례 가능성 있음"이지만, 재현 테스트를 쓰기 쉬운 일정이다.

### 3. W>1 에서 WAL 이 잘리지 않는다. 비용은 측정된 적이 없다

지속 부하에서는 잘라내기 지점이 생기지 않는다(§21.4). 결과로 (a) 파일이 삭제되지 않아 디스크 사용이 단조 증가하고, (b) `ReadAll` 이 마지막 잘라내기 지점 이후를 전부 메모리로 읽으며, (c) 재시작 시간이 가동 시간에 비례한다. 레코드 하나가 배치 전체(pre-prepare)를 담으므로 증가 속도는 처리량에 비례한다. 설계 문서는 이를 "상한 없음"으로 받아들였고(`design-state-wal-window.md` 138행), 같은 기능의 PR 문서는 "W ≤ 8 이면 보존량이 작다(슬롯당 2 레코드)"라고 쓴다(`docs/pr/feat-state-wal-window.md` 29행). 두 문장은 양립하지 않는다. 뒤의 문장은 창이 주기적으로 비는 경우에만 맞다. 게이지는 있지만 **그 값을 보고한 측정 결과를 `results/` 에서 찾지 못했다.** 파이프라인의 목적이 지속 부하에서의 처리량이므로, "지속 부하에서는 WAL 이 무한히 자란다"는 부수 효과는 논문에서 숨길 수 없다. 전용 잘라내기 레코드(설계 초안에서 버린 `WindowMark`) 없이 어떻게 상한을 두는지 답이 필요하다.

### 4. 독립 벤치는 WAL 을 쓰지 않는다

`bench/lib/node.go` 의 `memWAL` 은 "keeps nothing" 이다([node.go:169](SmartBFT_Pipeline/bench/lib/node.go#L169)). 1차–3차 벤치의 환경 설명도 "인메모리 WAL" 이다(`results/2026-12-03-third-bench/README.md` 환경 절). 실제 WAL 은 레코드마다 fsync 하고 뮤텍스로 직렬화되며 그룹 커밋이 없으므로, 시퀀스당 fsync 2회가 W 와 무관하게 순차로 쌓인다. 파이프라인의 처리량 이득이 fsync 지연에 의해 어디서 포화하는지는 **측정되지 않았다.** Fabric 측정은 실제 WAL 을 거치지만 Docker 위이고, `wal_latency_append` 같은 지표를 보고하지 않는다. "W 배 처리량"류의 주장은 fsync 가 병목이 아닌 조건에서만 성립한다는 단서가 필요하다.

### 5. "W=1 은 원본과 바이트 동일"은 검증되지 않은 주장이다

근거는 논증 하나와 정상 경로 3개 시퀀스의 플래그 테스트다. WAL 내용을 baseline 과 직접 대조하는 테스트가 없다(§21.5). 또 복원 동작은 W=1 에서도 다섯 가지가 다르다. "회귀 없음"을 논문의 전제로 삼으려면 (a) 같은 시나리오에서 두 바이너리의 WAL 레코드 열을 비교하는 테스트, (b) W=1 복원 차이의 목록이 필요하다.

### 6. 핵심 불변식이 주석으로만 존재한다

"잘라내기 규칙과 체크포인트 필터는 한 쌍", "prefix 규칙 때문에 WAL 의 시퀀스는 연속", "뷰·시퀀스당 pre-prepare 하나"는 코드 주석과 설계 문서의 문장이고, 런타임 단언도 모델 검사도 없다. 특히 세 번째는 `View` 인스턴스 수명에만 묶여 있어 실행 중 인스턴스 교체에서 깨질 수 있는 것으로 읽힌다(§25.5, 미확인). 원본에서 계승한 성질이라도, 창 크기만큼 영향이 커지는 이상 포크가 무엇에 기대는지 밝혀야 한다.

### 7. 복구 실패가 곧 기동 불가다

`Restore` 의 모든 오류는 `Panicf` 로 이어진다. 포크는 오류 조건을 늘렸다(연속성, `C+W` 초과, commit 단독). 앱이 블록 하나를 잃었거나 운영자가 W 를 줄였을 때 노드가 뜨지 않는다(S6, S7). baseline 은 같은 입력에서 시작한 뒤 sync 로 회복했다. "엄격해진 것은 좋다"고 할 수 있지만, 그러려면 손상 유형별로 거부와 계속 중 무엇을 택했는지와 그 이유, 운영 절차가 있어야 한다. 지금은 구조 오류는 panic, 증거 불일치는 Warn 후 계속이라는 비대칭만 있다.

### 8. 설계 문서와 코드가 어긋난다

`design-state-wal-window.md` §5 는 "마지막 레코드가 NV/VC 면 복원 없음" 이라고 쓰지만 코드는 VC 뒤에서 `InFlightData` 를 복원하고 `validateRestored` 를 추가했다. 변경은 뒤 커밋(`8f0da591`)에 있고 feat 5 문서는 갱신되지 않았다. 복구 알고리즘을 논문에 기술할 때 어느 쪽이 기준인지 정해야 한다.

---

## 복구가 의존하는 불변식과 그 강제 위치

| # | 불변식 | 강제 위치 | 강제의 종류 |
|---|---|---|---|
| I1 | prepare/commit 을 보내기 전에 해당 레코드가 fsync 돼 있다 | [view.go:820](SmartBFT/internal/bft/view.go#L820), [view.go:918](SmartBFT/internal/bft/view.go#L918) 의 호출 순서, [writeaheadlog.go:481](SmartBFT/pkg/wal/writeaheadlog.go#L481) | 코드 순서. 뷰 체인지 중 in-flight 커밋의 commit 은 **예외**(레코드 없음) |
| I2 | 마지막 truncating 레코드 앞에는 복구에 필요한 것이 없다 (= 그 시점에 더 낮은 시퀀스는 전부 전달됨) | `seq == v.ProposalSequence` ([view.go:820](SmartBFT/internal/bft/view.go#L820)), `tryDeliver` 가 뷰 고루틴을 막는다는 사실 | 논증. 단위 테스트 1개 |
| I3 | 전달된 시퀀스는 앱 체크포인트에 내구적으로 반영돼 있다 | 라이브러리 밖(애플리케이션) | **가정.** 깨지면 기동 불가(S6) |
| I4 | 경계 이후의 WAL 시퀀스는 `C+1` 부터 연속이고 `C+W` 이하다 | 쓰기 쪽은 prefix 규칙(논증), 읽기 쪽은 `filterInFlight` ([state.go:427](SmartBFT/internal/bft/state.go#L427), [state.go:467](SmartBFT/internal/bft/state.go#L467)) | 읽을 때 검사, 위반 시 panic |
| I5 | 복원된 슬롯은 전부 한 뷰에 속하고 그 뷰는 노드의 현재 뷰다 | 앞 절반만 `filterInFlight` ([state.go:439](SmartBFT/internal/bft/state.go#L439)). **뒤 절반은 강제되지 않는다** ([util.go:476](SmartBFT/internal/bft/util.go#L476)) | 부분 강제 (§24.3) |
| I6 | 한 뷰의 한 시퀀스에 pre-prepare 는 하나만 받아들인다 | `storePrePrepare` ([view.go:651](SmartBFT/internal/bft/view.go#L651)), 재시작 뒤에는 복원된 슬롯 | `View` 인스턴스 수명 안에서만 (§25.5) |
| I7 | commit 을 보낸 슬롯은 재시작 뒤에도 prepared 로 보고된다 | `storePrepared` ([state.go:91](SmartBFT/internal/bft/state.go#L91)), `restoreInFlightBeforeViewChange` | NV 경계, 뷰 필터, `validateRestored`, `foldSlots` 덮어쓰기에서 **깨질 수 있음**(도달 가능성 미확인) |
| I8 | 뷰 체인저는 복원이 끝난 `InFlightData` 를 읽는다 | `ControllerStartedWG` ([viewchanger.go:172](SmartBFT/internal/bft/viewchanger.go#L172)) | 동기화로 강제 |
| I9 | `InFlightData` 는 버려진 뷰의 접미사를 담지 않는다 (D1) | `changeView` 의 `clearAbove` ([controller.go:492](SmartBFT/internal/bft/controller.go#L492)) | 실행 중 경로만. 재시작 경로는 강제 없음 |
| I10 | W 는 재시작 사이에 줄지 않는다 | `filterInFlight` 의 오류 | 읽을 때 검사, 위반 시 panic |
| I11 | 로컬 WAL 의 내용은 내가 쓴 그대로다 | CRC32C 체인, 파일 시스템 | 무결성만. 서명·제안 재검증 없음 |

---

## 미확인 목록

1. §24.3 의 일정이 실제로 재현되는가, 그리고 stale in-flight 보고가 `CheckInFlightPrefix` 의 안전성 논증에 영향을 주는가.
2. §25.5 의 "실행 중 `View` 교체로 같은 (뷰, 시퀀스)에 두 번 prepare" 가 도달 가능한가(baseline 포함).
3. §24.4 첫 행: NV 뒤 pre-prepare 가 있는 WAL 로 재시작할 때 컨트롤러 뷰와 `View.Number`/`LeaderID` 의 불일치가 실제로 생기는가.
4. W=1 에서 뷰 체인지, sync, 재시작이 섞인 경로의 WAL 레코드 열이 baseline 과 같은가.
5. `validateRestored` 가 commit 을 버리는 WAL, 같은 시퀀스의 pre-prepare 가 둘인 WAL 이 정상 실행에서 만들어질 수 있는가.
6. NewView 처리 중 크래시(S10) 뒤의 라이브니스.
7. Fabric 의 `SyncOnStart` 기본값과 블록 기록의 내구성(S6 의 도달 가능성).
8. Fabric 강제 종료 셀에서 복원 로그와 원장 일치를 검사했는가.
9. 지속 부하에서의 WAL 크기 증가율, 재시작 시간, `wal_latency_append` 분포(측정 자체가 없음).
10. Docker 위 fsync 가 실제 매체 동기화를 대표하는가.
