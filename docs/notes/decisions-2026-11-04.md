# 병합 후 리뷰 결정 목록 (2026-11-04)

feat 4 (`feat/pipeline-window`, PR #4, merge `323db6b2`) 병합 보고에 대한 리뷰어 판정과 feat 5·6 착수 전 결정. 게이트 결과와 diff 핵심은 승인 기준 충족.

## 편차 2개 판정

| # | 편차 | 판정 | 기록 |
|---|---|---|---|
| 1 | `changeView` 에서 `Batcher.Reset` 을 `startView` 앞으로 | **승인**, 단 "설계 편차" 가 아니라 **proposer 고루틴 분리가 드러낸 순서 의존성**. 닫힌 배처에 토큰 → 새 리더 침묵은 라이브니스 버그 | [leader-token-flow.md](leader-token-flow.md) 회수 규칙 **R8 (배처 열기 → 뷰 시작 → 토큰 발급)** 로 추가. feat 6 이 뷰 체인지 경로를 다시 건드릴 때 불변식으로 유지. W=1 메시지 집합 불변은 히스토그램 테스트가 이미 보장 → 추가 확인 불필요 |
| 2 | 히스토그램: 구조적 종류 정확 일치, 변동 종류 범위 | **승인** | 논문 본문: "pre-prepare/prepare/commit/view-data/new-view 메시지 수가 원본과 정확히 일치". 범위 비교 종류는 각주 |

## feat 5 (`feat/state-wal-window`) 착수 전 결정

**순서 고정: feat 5 → feat 6.** 뷰 체인지 다중 복구(feat 6)는 "내가 WAL 에 뭘 들고 있는가" 를 `InFlightData` 에서 읽는데, 현재 `PersistedState.Restore` 가 마지막 1~2 레코드만 복원하므로 feat 6 을 먼저 하면 재시작 후 뷰 체인지가 잘못된 in-flight 집합을 보고한다.

| 결정 사항 | 선택 | 근거 |
|---|---|---|
| WAL 레코드 형식 | **슬롯별 레코드를 그대로 쌓고 `Restore` 가 "마지막 경계 이후 전부" 를 읽는다** (대안: 윈도우 스냅샷 1개 — 복잡, 작음) | W ≤ 8 이면 레코드 수가 적다. `truncateTo` 를 **"low 슬롯 커밋 시"** 로 바꾸면 자연스럽게 정리된다. feat 4 가 유지한 `Save(pp, true)` 가 여기서 바뀐다. 경계 = 마지막 결정 레코드와 `NewView` 레코드(D1, [viewchange-trace.md](viewchange-trace.md) "D1 코드 확인") |
| 복원 후 토큰 수 | feat 4 불변식 **`len(token) + inflight + restored == W`** 그대로 | `startView` 의 `W − restored` 발급이 이미 이를 가정. `Restore` 가 복원한 개수를 정확히 돌려주면 끝 |
| 병합 기준 | feat 4 의 "W>1 in-flight 재시작 거부" (`InFlightSequenceInWAL` + `Consensus.Start` error) **제거**, 그 자리에 **in-flight 2개 이상 상태에서 Restart → 같은 슬롯 집합 복원 → 정상 커밋** 통합 테스트 | `TestPipelineRestartWithInFlightIsRejected` 를 복원 성공 테스트로 교체 |

## feat 6 (`feat/viewchange-multi-inflight`) 전 확인 — D1 과 미전달 commit 서명

질문: in-order 게이트가 보관하는 미전달 commit 서명이 D1 파기 대상에 포함되는가. `InFlightData`(ViewChanger 소유) 에 복사본이 남으면 D1 위반.

**결과 (코드 확인, main `323db6b2`):**
- 게이트 버퍼(`View.slots[seq].signatures`, 투표, `verifiedSigs`) 는 View 안에 있고 `View.Abort()` 로 자동 소멸 → **충족**.
- `InFlightData.entries` 는 모든 `State.Save` 가 seq 키로 채우며, 삭제는 `decide → pruneDelivered` 와 `sync → clearUpTo` 두 곳뿐. **뷰 체인지 경로(`abortView`/`changeView`/`startView`/`processNewViewMsg`) 에 clear 가 없다** → W>1 에서 폐기 접미사 항목(제안 + prepared 플래그)이 남는다 → **D1 위반**. 2026-11-02 노트의 "abortView 의 `InFlightData.clear` 를 일반화" 는 전제가 틀렸다(baseline abortView 는 InFlightData 를 건드리지 않음).
- 노출: 뷰 v 의 `p..p+2` 중 `p` 만 복구된 뒤 v+1 이 `p+1` 을 제안하기 전에 다시 뷰 체인지가 나면 옛 `p+1` 이 in-flight(prepared) 로 보고된다. 전달 기준 안전성은 Lemma 2 로 유지되지만 feat 6 의 다중 ViewData 에서는 폐기 항목이 복구 후보에 섞인다.
- WAL 쪽은 `NewView` 레코드가 경계라 재시작 경로는 충족; feat 5 의 "경계 이후 전부 읽기" 가 이 경계를 지켜야 한다.

**feat 6 요구 사항 (확정):** `InFlightData.clearAbove(seq)` (`s > seq` 삭제) 를 `Controller.changeView` 의 `startView` 직전에 `clearAbove(newSeq)` 로 호출. **`> low` 만** 지운다 — W=1 의 단일 항목은 항상 `≤ low`(복구된 항목 `low−1`, 미복구 항목 `low`) 이므로 no-op 이고 ViewData 바이트 동일; `≥ low` 를 지우면 baseline 의 미복구 in-flight 이월(PBFT prepared 인증서 이월)이 깨진다. 히스토그램 테스트 + `InFlightData` 단위 테스트로 고정. 상세 표: [viewchange-trace.md](viewchange-trace.md).

## 남은 사항

- **원격 브랜치**: 병합된 `feat/` 브랜치는 보존, merge commit 이 기준 — [branch-policy.md](../branch-policy.md) §4 에 추가.
- **1차 벤치 (feat 5·6 착수 전)**: `bench/lib` 로 N=4, W ∈ {1,2,4,8}, 모사 RTT ∈ {0,50,100} ms 를 짧게 돌려 "W 를 키우면 TPS 가 오르는가" 추세만 확인. 오르지 않으면 `Controller.Decide` 블로킹(열린 질문 ③)을 먼저 보며, 그 결과가 feat 6 설계에도 영향. 결과: [results/2026-11-04-first-trend/](../../results/2026-11-04-first-trend/README.md).

  **1차 벤치 결과 (2026-11-04, N=4, K=256 closed-loop, 배치 50, 15 s/셀, 뷰 체인지 0):**

  | RTT | W=1 | W=2 | W=4 | W=8 |
  |---|---|---|---|---|
  | 50 ms | 613 TPS / 407 ms | 1,213 / 242 | 2,425 / 89 | 3,077 / 81 |
  | 100 ms | 317 / 783 | 633 / 467 | 1,253 / 160 | 1,573 / 156 |
  | 100 ms, K=1024 | 317 | 633 | 1,253 | **2,506 (= 8×)** |

  - **W 를 키우면 TPS 가 오른다**: RTT 50/100 에서 W 당 거의 선형(2배씩). W=4→8 의 꺾임은 K=256 이 배치 8개를 못 채운 부하 상한이며 K=1024 에서 사라짐. 다음 실험은 K ≥ 2·W·batch, W=16 까지.
  - **열린 질문 ③ (Decide 블로킹)**: 결정당 Deliver ≈ 13 µs(RTT 0) / ≈ 100 µs(RTT 50/100) 로 결정 주기의 0.1 % 수준 → **병목 아님**, feat 6 설계에 제약 없음. 실제 앱(fsync·블록 검증)을 모사한 Deliver 지연 셀은 다음 실험에 추가.
  - **RTT 0 은 무효**: 단일 머신 CPU 경합으로 팔로워가 창 밖 commit 을 보고 `Sync()` 를 반복(W=1 에서도 83회). 노드별 프로세스/GOMAXPROCS 분리 후 재측정.
  - **관찰 (후속 후보)**: W>1 에서 리더의 6 s 재전송이 이미 전달한 팔로워에 `Got pre-prepare for sequence N but we're in sequence N+k` Warn 을 남김(셀당 6–12). 손실·뷰 체인지 없음. prev 링의 중복 pre-prepare 로그 레벨 분기(W>1) 또는 gap-triggered 재전송과 함께 처리.

## 4라운드 (2026-11-04 후반) — D1 조건, 재전송 Warn, feat 5 체크포인트 필터

리뷰어 판정: D1 결정 **승인(조건 1)**, 재전송 Warn **지금 처리**, feat 5 **Restore 체크포인트 필터 추가**. feat 5 설계 문서 제출 후 feat 6 은 D1·sync 순서까지 포함해 설계 리뷰 1회 더.

### D1 조건: sync 경로의 `clearUpTo` 와 `clearAbove` 의 순서

질문: sync 뒤 `changeView` 가 불리면 `clearUpTo(syncedSeq) → clearAbove(low)` 로 두 번 지우는데, sync 로 low 가 점프했을 때 `clearAbove` 의 low 가 **새 low** 임이 보장되는가.

**코드 확인 (main `323db6b2`, `controller.go`):**
- `run()` 의 sync 분기: `view, seq, dec := c.sync()` → `c.changeView(view, seq, dec)`. `sync()` 안에서 `Checkpoint.Set(latest)` → `newProposalSequence = latestDecisionSeq + 1` → `maybePruneInFlight → clearUpTo(latestDecisionSeq)` 순으로 끝나고, `changeView` 는 그 `newProposalSequence` 를 **인자로** 받는다.
- 따라서 feat 6 의 호출은 `c.InFlight.clearAbove(newProposalSequence)` — `changeView` 의 인자이며, `c.currView.ProposalSequence` 나 `ViewSequences`(둘 다 **옛 뷰의 low**) 를 읽으면 안 된다. 인자를 쓰면 순서는 `clearUpTo(S) → clearAbove(S+1)` 이고 남는 집합 ⊆ `{S+1}` — baseline `maybePruneInFlight` 가 "아직 유효할 수 있다" 며 남기는 in-flight(`seq == synced+1`) 와 정확히 같은 항목이다.
- `changeView` 호출 4곳의 인자 모두 **새 low** 다: ① ViewChanger 경로 `newView.proposalSeq` = `commitInFlightProposal` 뒤의 `mySequence+1` (`viewchanger.go:1228`), ② sync 경로 `latestDecisionSeq+1`(또는 sync 가 결정을 안 가져왔으면 `latestSeq()+1`), ③ sync 무결과 재시작 경로 `ViewSequences.ProposalSeq` = 중단된 뷰의 low(그 위 항목은 중단된 뷰 인스턴스의 슬롯이므로 삭제가 맞음), ④ 로테이션 `md.LatestSequence+1`.

**feat 6 테스트 항목 (추가):** `TestInFlightClearedAfterSyncAndViewChange` — in-flight `p..p+2` 상태에서 (a) sync 가 `p+2` 까지 가져오면 `changeView` 뒤 `InFlightData` **비어 있음**; (b) sync 가 `p` 까지만 가져오면 남는 항목은 `{p+1}` 하나(= 새 low, baseline 의 이월 의미). 컨트롤러 단위 테스트(`controller_window_internal_test.go`) 로 두 경우 모두 고정.

### 논문 구현 장 단락 초안 (리뷰어 제안)

> SmartBFT 의 "단일 in-flight" 가정은 설정값이나 명시적 검사로 코드에 드러나 있지 않다. 뷰 체인지가 다음 뷰로 넘길 제안을 담는 `InFlightData` 는 모든 WAL 기록 시점에 덮어쓰기로 갱신되고, 삭제 지점은 결정 전달 직후(`decide`)와 동기화 직후(`sync`) 두 곳뿐이다. 항목이 하나뿐이면 다음 기록이 이전 항목을 덮어쓰므로 뷰 체인지 경로에서 따로 비울 필요가 없었고, 그 결과 "뷰 체인지 시 폐기된 상태를 버린다" 는 요구(D1)는 코드 어디에도 적혀 있지 않은 **암묵적 불변식**으로만 성립해 왔다. 항목을 seq 별로 다중화하자 이 불변식이 깨졌고, 이는 파이프라이닝 미지원이 하나의 설계 결정이라기보다 상태 저장·뷰 체인지·WAL 복원 전반에 스며든 가정이었음을 보여준다. 본 구현은 뷰 시작 지점(`changeView`)에 `clearAbove(newLow)` 를 두어 이 불변식을 명시적 코드로 바꾸되, `> low` 만 삭제해 깊이 1 에서는 바이트 수준으로 원본과 같은 뷰 체인지 메시지를 유지한다.

(출처: 위 "feat 6 전 확인" 과 [viewchange-trace.md](viewchange-trace.md) D1 코드 확인. 논문 본문에서는 `InFlightData` 등 식별자 대신 서술어로 바꿔 쓴다. 같은 장에 "연구 과정에서 발견해 보고한 원본 결함" 한 줄: WAL 복원이 체크포인트를 무시해 stale 제안을 되살리는 결함 — upstream 이슈 [hyperledger/SmartBFT#752](https://github.com/hyperledger/SmartBFT/issues/752), 재현 `results/2026-11-04-baseline-stale-restore/`.)

### 6초 재전송 Warn — `fix/pipeline-resend-noise` (PR #5)

기능 문제는 아니지만 실험 로그 품질을 위해 지금 처리. 두 변경 모두 **W>1 전용**(W=1 바이트·로그 동일), 별도 `fix/` 브랜치로 (브랜치 정책 §1 에 `fix/` 추가).

| # | 변경 | W=1 보존 근거 |
|---|---|---|
| 1 | `handlePrevSeqMessage` 의 "이미 전달한 seq 의 pre-prepare" 로그를 **W>1 이면 Debug**, W=1 은 Warn 유지 | `TestTwoPrePreparesInARow` 가 W=1 Warn 을 단언하는 것은 `storePrePrepare` 쪽 메시지이고, prev 링 메시지도 W=1 분기를 그대로 둠. 새 테스트 `TestViewPrevSeqPrePrepareLogLevel` (depth 1 Warn / 2·4 Debug) |
| 2 | `resendPrePrepares` 대상을 "미커밋 슬롯(`< slotCommitted`)" 에서 **"리더 기준 prepare 정족수 미달 슬롯(`< slotPrepared`)"** 으로 축소 | W=1 은 `resendTick == nil` 이라 호출 자체가 없음. 근거: prepare 정족수가 모였으면 정족수 노드 전부가 그 pre-prepare 를 갖고 있고(D2 접두사 규칙으로 그 아래도), 그 밖의 ≤ f 노드는 prev 링·sync 로 따라오는 baseline 경로. 새 서브테스트 "depth 2 does not resend prepared sequences" |

설계 문서 반영: [design-pipeline-window.md](design-pipeline-window.md) §5.4. PR 본문: [../pr/fix-pipeline-resend-noise.md](../pr/fix-pipeline-resend-noise.md).

### feat 5 추가 확인 — Restore 의 체크포인트 필터

지적: truncateTo 를 "low 슬롯 커밋 시" 로 바꾸면 복원 시작점이 마지막 truncate 지점이 된다. 노드가 low 를 커밋(전달)하고 다음 truncate 전에 죽으면 경계 뒤에 **이미 커밋된 low 의 레코드**가 남고, 이를 in-flight 로 복원하면 중복 전달 시도(`MutuallyExclusiveDeliver` 가 막음)와 함께 토큰 계산 `W − restored` 가 1 틀어진다.

**결정:** `Restore` 는 fold 결과 중 `seq ≤ 체크포인트 seq`(`Checkpoint.Get()` 의 `LatestSequence`; Deliver 직후 갱신) 인 항목을 **버린다**. baseline 의 `recoverPrepared` 가 `v.ProposalSequence > seq` 를 "safely committed" 으로 버리던 분기의 일반화이며, W=1 에서는 그 분기와 동일하게 동작한다(`recoverProposed` 쪽은 W=1 에서 `seq ≤ 체크포인트` 인 PP 가 경계 뒤에 남을 수 없어 영향 없음). 상세: [design-state-wal-window.md](design-state-wal-window.md) §5.

## 5라운드 — feat 5 설계 승인 (2026-11-04)

승인. truncateTo 는 리뷰어 의도("low 전달 시 truncate 레코드")와 달랐으나 설계안(PP 저장 시 `seq == low` 플래그) 채택, **truncateTo 규칙 + 체크포인트 필터 = 한 쌍** 명시. 열린 질문 결정: ① 보존량 상한 없음 + `wal_records_since_boundary` 메트릭, ② 필터 W=1 적용 + "W=1 편차 4번" + baseline 재현(→ 재현됨, 뷰 체인지 없음, upstream 이슈 [#752](https://github.com/hyperledger/SmartBFT/issues/752) 게시 2026-11-04), ③ `seq > C+W` error + PipelineDepthMax 안내 문구, ④ 복원 슬롯은 PR #5 재전송 규칙 대상에 포함, ⑤ 뷰 불일치 레코드는 버리고 Warn. 상세: [design-state-wal-window.md](design-state-wal-window.md) §12. feat 6 설계 문서에 D1·sync 순서 테스트 2 케이스를 그대로 가져간다.

## 6라운드 — upstream 테스트 조정 승인·이슈 게시 승인·feat 6 설계 항목 (2026-11-04)

- **#739 의도 확인**: PR 본문·커밋 메시지는 WAL 파일 증가(issue #736) 수정이며 테스트는 "in-flight proposal restart test 를 10회 재시작·파일 수 불변으로 강화" 한 것. `git log -S` 로 테스트 이름이 #739 에서 처음 등장. "sync 후에도 복원" 의도 없음 → `RestartSync(false)` 조정 정당. 이슈 본문에 한 문단으로 기재.
- **이슈 게시 조건 3개 확인**: (1) upstream main `f55a7d12` 워크트리에 재현 테스트만 넣어 실행 → 동일 재현(포크 하네스 불필요; 테스트는 upstream `test/` 하네스만 사용). (2) 제목은 현상, 체크포인트 필터는 "One possible fix" 로 마지막, 연구 언급 없음. (3) 범위: 안전성 위반 아님, 라이브니스 지연, 영향 노드 1개면 뷰 체인지 없음, f+1 동시 재시작 시 불필요한 뷰 체인지 가능. → **게시: [hyperledger/SmartBFT#752](https://github.com/hyperledger/SmartBFT/issues/752)**.
- feat 6 설계 문서 항목(재확인분 포함): [design-viewchange-multi-inflight.md](design-viewchange-multi-inflight.md).

## 7라운드 — feat 6 설계 리뷰 1차 (2026-11-05)

리뷰어 수정·요구: (1) 안전성 명제를 S1(결정 보존)/S2(결정 가능 값 보호)/S3(순서·비확정) 세 조건으로 바꾸고 Lemma 1–5 와 `CheckInFlight`/`validateNewViewMsg` 분기 대응표, A2 의 f+1 논증 명시; (2) "NewView 경계 뒤만 읽으니 WAL 자동" 가정 철회 → 단일 경계 원칙(`InFlightData`·View 슬롯·`incMsgs`·`inFlightAttempt`·WAL 재생)을 자료구조별 코드 위치 표로, 뷰 체인지 중 재시작 테스트; (3) 복원 슬롯 → `InFlightData` 등록 경로 + 등록 시 proposal·prepared 증거·view·seq 일치 검증; (4) 혼합 배포 비지원 확정, `validateViewDataMsg` 에서 거부 + Warn; (5) 뒤처진 리더 확인 항목 4개를 테스트로, "반복 리더 변경 후 결정값 유지"(S1 실험 검증) 를 병합 기준에 포함.

반영: [design-viewchange-multi-inflight.md](design-viewchange-multi-inflight.md) §14.1–14.5, §15. 리뷰어 결정 요청 2건: **S2 문구 정정**("정직 노드 하나라도" → "정직 노드 f+1 개 이상 prepared"; A2 를 1 로 낮추면 바이잔틴 1개가 라이브니스를 막아 baseline 설계와 어긋남) 과 **upstream #748 방식의 VC-마지막 복원을 feat 6 에 포함**(뷰 체인지 중 재시작한 노드가 접두사 prepared 증거를 잃는 라이브니스 손실 때문). 발견: VC 레코드의 `next_view` 는 떠나는 뷰 번호(`viewchanger.go:440-446` 가 `currView` 갱신 전에 저장), `StorePrepares(view, seq)` 가 view 인자를 쓰지 않음(등록 검증 5항), 같은 뷰 번호 인스턴스 재시작 뒤 옛 PP 충돌은 baseline 구조(§14.2-e, 후속 fix 후보).

## 8라운드 — feat 6 설계 결정 2건 확정, 구현 착수 (2026-11-05)

- **S2 정정 승인**, 문구는 "커밋 가능성" 기준(설계 문서 §16). S2 는 A2 가 아니라 **B 불성립**(정직 f+1 prepared ⇒ noInFlight ≤ 2f < 2f+1)으로 보장; A2 의 역할은 L(라이브니스); A2·B 모두 아니면 S3 실패·재시도(라이브니스는 다른 2f+1 집합 수집에 의존).
- **#748 방식 포함 승인**(안전성 사안): VC 마지막이면 그 앞 접두사를 `InFlightData` 에만 복원. view 필터는 VC 레코드 `next_view`(= 떠나는 뷰) 와 같은 view. 테스트 `TestRestoreAfterViewChangeRecordKeepsPrefixInFlight`.
- 병합 기준: §14 체크리스트 5 + L3 + #748 테스트 + 혼합 배포 거부 테스트. `feat/viewchange-multi-inflight` 착수.

## feat 6 병합 (2026-11-05)

PR #7 → merge `e845b957`. 커밋 6개(a D1·복원, b proto·뷰 체인저, c 통합 테스트, d 재전송 `head` 경쟁 수정, e feat 5 리더 재시작 테스트 교정, f `Batcher.Closed` 경쟁 수정). 게이트: lint 0, mockery 무변경, 단위 -race ok, 통합 222 s, 신규+히스토그램 -race 192 s. 구현 메모는 설계 문서 §17. 리뷰어 보고 사항: (1) A2 의 실제 의미(pre-prepared 집계), (2) 뷰 시작 경쟁(baseline 구조, 재전송만으로 부족 → 테스트는 하트비트 클록 침묵으로 유발; 후속 후보 3개), (3) 데이터 레이스 2건이 PR #4·#5 에 잔존했던 점.

## 9라운드 — feat 6 병합 확인, 발견 3건 판정, 다음 순서 (2026-11-05)

(a) A2 의 f+1 이 "실제로 제안된 값" 을 보장하는 연결 문장 추가(설계 §18). (b) 뷰 시작 경쟁은 논문의 리더 크래시 실험에 직접 나타나므로 feat 7 전에 `fix/view-start-race`(리더 재전송에 자기 prepare 포함). (c) 모든 PR 게이트에 통합 스위트 -race 1회 추가(branch-policy §4). 다음 순서: fix → 2차 벤치(프로세스 분리, p50/p99, W∈{1,2,4,8}×RTT∈{0,50,100,200}, 리더 크래시 복구 1셀) → feat 7 config-barrier → 8 api-prev-proposal → 9 fabric verifier → Fabric+netem+Caliper 1차 → adaptive-batch 조정 → 10 adaptive-depth(목표 함수는 p99 vs W 곡선으로 결정). branch-policy §3 재번호.

## 2차 벤치 결과와 발견 2건 (2026-11-05) — 리뷰어 결정 요청

결과: [results/2026-11-05-second-bench/](../../results/2026-11-05-second-bench/README.md) (프로세스 분리, GOMAXPROCS=2/노드, K=1024, W∈{1,2,4,8}×RTT∈{0,50,100,200}, 리더 크래시 W=4·W=1 @RTT 50). 하네스: `bench/cmd/node`, `bench/cmd/matrix`, `bench/lib/tcp.go`.

- **정상 셀은 1차와 일치**: W=1 603/313/160 TPS(RTT 50/100/200), W=8@50 4,586(≈7.6×), p99 는 ~1/W 로 감소(RTT 50: 1,746→289 ms; RTT 200: 6,479→1,030 ms, 꺾임 아직 없음). 뷰 체인지 0, 프레임 드롭 0.
- **발견 A — 팔로워 탈락(fall-out, W>1)**: 팔로워가 리더 low 보다 2 이상 뒤처지면 리더의 새 pre-prepare(seq ≤ 리더 low+W−1)가 팔로워 수용 창 `[low_f, low_f+W]` 밖이라 **조용히 버려지고**, f+1 commit 을 보고 sync 로만 회복하는데 그 사이 in-flight 를 또 놓쳐 파도마다 반복. 팔로워 2개가 빠지면 리더(commit 3 필요)가 다음 재전송(6 s)까지 멈춘다. GOMAXPROCS=2 지터에서 확률적으로 발생(※ 셀: RTT 0 의 W>1 전부, RTT 50/100/200 일부; W=4@50 동일 조건 2회가 2,173 vs 550 TPS). 1차 벤치(GOMAXPROCS=10, 인메모리)에서는 안 보임. **설계 문제**: 창이 팔로워 자신의 low 기준이라 f 개 느린 팔로워는 리더 파이프라인에서 밀려난다(W=1 은 리더가 1 이상 앞설 수 없어 노출 안 됨). 후보: (i) 수용 창을 `[low, low+2W]`(또는 리더 하트비트의 low 기준)로 확장, (ii) 간극 발견 시 팔로워가 pre-prepare 요청(새 메시지), (iii) 리더가 하트비트 low 로 느린 팔로워를 감지해 제안 속도 조절. **권고: (i) — 수용만 넓히고 처리 창 `[low, low+W)` 은 유지(D2 불변), W=1 은 `[S, S+1]` 그대로이므로 바이트 동일.** `fix/follower-window` 로 feat 7 전에.
- **발견 B — W=1 리더 크래시 복구 실패(뷰 시작 경쟁, baseline 구조)**: 리더 SIGKILL 뒤 W=4 는 1회 뷰 체인지, 2.68 s 에 첫 전달(PR #8 재전송 500 ms 덕). **W=1 은 뷰 1→2→3→4 가 2.6 s 마다 같은 경쟁으로 실패**(새 리더가 NewView 처리 직후 0.3 ms 안에 PP·prepare 를 보내고, 팔로워는 NewView → 뷰 설치 전에 PP 가 도착해 버림; W=1 은 재전송 없음) → `ViewChangeTimeout` 20 s 뒤 뷰 5 에서 30.6 s 만에 복구. **baseline 결함**(N=4 에서 리더가 죽어 3 노드만 남으면 재현) → upstream 이슈 후보 #2(재현은 본 하네스 `cmd/matrix -mode crash`). 논문: "원본은 리더 크래시 후 첫 제안이 뷰 설치와 경쟁해 복구가 ViewChangeTimeout 에 좌우되고, 제안 기법의 재전송이 이를 제거" 로 서술 가능. W=1 바이트 동일 원칙상 포크는 W=1 재전송을 켜지 않음.
- RTT 0 열: W=1 은 유효(sync 는 있으나 리더 무중단, 131,818 TPS), W>1 은 발견 A 로 무효.
- 1차 전체 실행은 Mac 유휴 슬립으로 폐기(`caffeinate -is` 로 재실행; 노드가 `clock_jump_ms` 기록).

**결정 요청:** (1) 발견 A 의 (i) 를 `fix/follower-window` 로 feat 7 전에 넣을지, (2) 발견 B 의 upstream 이슈 게시, (3) adaptive-depth 목표 함수는 발견 A 수정 후 ※ 없는 매트릭스를 다시 뽑은 뒤 정하는 것이 맞는지.

## 10라운드 — 발견 A·B 판정, 재측정 순서 (리뷰 수신, 실행 2026-12-03)

1. **`fix/follower-window` 승인 — PBFT 워터마크 방식.** `seq < low` 는 버림, `seq ≥ low` 는 메모리 상한(4W 슬롯)까지 보관, 처리는 `[low, low+W)`. 상한 초과는 버림. W=1 은 `{S, S+1}` 유지(바이트 동일). "보관한 pre-prepare + commit 정족수로 sync 없이 따라잡기" 는 지금은 하지 않음. **병합 기준:** RTT 0 에서 W∈{2,4,8} 이 15 s 를 ※(팔로워 sync) 없이 완주, 느린 팔로워 2개(GOMAXPROCS 1) 주입 셀 추가.
2. **발견 B upstream 보고 승인.** 조건은 #752 와 동일: baseline 만으로 재현, 제목은 현상("First pre-prepare after view change lost when it arrives before followers install the new view; recovery waits for ViewChangeTimeout"), 수정안은 제안으로(PR #8 의 재전송 또는 뷰 설치 전 도착 메시지 버퍼링). 재현은 bench 가 아니라 upstream `test/` 하네스로 작성, #752 상호 참조. 논문: 두 건을 "연구 과정에서 발견·보고한 원본 결함" 으로 묶고, B 는 부수 결과(W=4 2.68 s vs W=1 30.6 s). Fabric 크래시 셀은 baseline 과 "W=1 + 재전송" 둘 다 측정.
3. **adaptive-depth 목표 함수는 재측정 뒤 결정.** N=7, N=10 셀 추가. N² 메시지에서도 무릎(knee)이 안 보이면 적응형 깊이를 "팔로워 뒤처짐 완화"(리더가 prepare 도착 분포로 뒤처짐을 감지해 W 를 낮춤)로 좁힌다.
4. 순서: `fix/follower-window` → 재측정(※ 없는 매트릭스 + N 스윕 + 크래시 셀 baseline/W=1/W=4) → upstream 이슈 2 → feat 7 config-barrier → 8 → 9 → Fabric 1차 → adaptive-batch 조정 → feat 10.

### 실행 중 내린 선택 (사용자 위임 "너가 선택하고", 2026-12-03)

- **하트비트 임계값을 `fix/follower-window` 에 포함.** 수용 창만 넓히면 `handleHeartBeat` 의 `ourSeq+1 < hb.Seq → Sync` 가 같은 팔로워를 sync 로 보내 효과가 없다. 같은 상수(`acceptDepth`)로 두 규칙을 묶음. W=1 은 A=1 로 원문 그대로.
- **발견 B 는 새 이슈가 아니라 upstream [#810](https://github.com/hyperledger/SmartBFT/issues/810) 의 코멘트로 보고.** 2026-12-02 에 upstream 메인테이너가 같은 현상("A message of a new view that arrives before the node starts that view is lost")을 이슈로 올렸다. 중복 이슈 대신 재현 조건(N=4, 리더 정지, 3 노드 생존)과 복구 시간 수치를 그 이슈에 보탠다.
- **#752 는 upstream 에서 수정 완료**(2026-11-04, upstream PR #753).
- **upstream sync 는 feat 7 뒤로 미룸.** upstream main 이 f55a7d12 → 46d5d10f (28 커밋, "carried proposal" 연속 변경 #770–#809)로 뷰 체인지·재시작·sync 경로가 크게 바뀌어 feat 5·6 과 충돌 범위가 넓다. baseline 태그 32a628d6 는 그대로.
