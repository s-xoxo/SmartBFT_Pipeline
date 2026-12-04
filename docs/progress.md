# 진행 기록

SmartBFT 포크 main 에 들어간 변경과 그 근거 PR. 논문 구현 장에서 "이 변경은 커밋 X" 로 지칭할 때 이 표를 쓴다.

| 날짜 | 순서 | 브랜치 | PR | merge commit | 내용 | 플래그 |
|---|---|---|---|---|---|---|
| 2026-11-02 | — | baseline | — | 32a628d6 (태그) | upstream hyperledger-labs/SmartBFT main, 비교군 | — |
| 2026-11-02 | — | main | — | ea1d499d | PR 템플릿 추가 (문서) | — |
| 2026-11-02 | 1 | feat/metrics-round-latency | [#2](https://github.com/s-xoxo/SmartBFT/pull/2) | fa0ae1ad | seq 별 라운드 지연, WAL append 지연, in-flight 수, 풀 바이트, 배치 충만 사유 메트릭. 프로토콜 무변경 | 없음 |
| 2026-11-02 | 2 | feat/pipeline-config | [#1](https://github.com/s-xoxo/SmartBFT/pull/1) | d9d36397 | `PipelineDepthMax`·`AdaptiveBatch` 필드, `Validate()` 규칙(depth>1 ⇒ rotation off, W×count ≤ pool), 하네스 `Restart()` 전체 설정 유지, `newNodeWithConfig`, reconfig 변환기 | 둘 다 (기본값 원본) |
| 2026-11-02 | 3 | feat/adaptive-batch | [#3](https://github.com/s-xoxo/SmartBFT/pull/3) | 5ae45b7c | `BatchParams` atomic + `SetBatchParams`, 풀 getter 3개, `BatchTuner`(C: FULL+backlog AIMD, T: 충만율, 지연 가드=슬라이딩 윈도우 최소, 나이 가드, 유휴 완화), `Consensus.BatchTunerConfig` 주입, 메트릭 4개. 전체 스위트 129s | `AdaptiveBatch` |
| 2026-11-03 | 4 | feat/pipeline-window | [#4](https://github.com/s-xoxo/SmartBFT/pull/4) | 323db6b2 | View 를 seq 별 슬롯 윈도우로 재구성(수용 `[low, low+W]`, 처리 `[low, low+W)`, D2 접두사 규칙, in-order Deliver, `advanceLow`), 리더 토큰 cap-W 세마포어 + `proposerLoop`(R1–R7), 요청 풀 예약, `InFlightData` seq 키, W>1 전용 pre-prepare 재전송·중복 로그 분기, W>1+WAL in-flight 재시작 error 거부. W=1 메시지 히스토그램 동일성 테스트(golden = baseline 태그). 전체 스위트 150s | `PipelineDepthMax` |
| 2026-11-04 | — | fix/pipeline-resend-noise | [#5](https://github.com/s-xoxo/SmartBFT/pull/5) | db03681c | W>1 전용: pre-prepare 재전송 대상을 "prepare 정족수 미달 슬롯" 으로 축소, prev 링의 중복 pre-prepare 로그 Debug(W=1 Warn 유지). 1차 벤치의 Warn 소음 제거. 전체 스위트 155s | `PipelineDepthMax` (>1 에서만) |
| 2026-11-04 | 5 | feat/state-wal-window | [#6](https://github.com/s-xoxo/SmartBFT/pull/6) | aab360af | WAL 다중 in-flight 복원: `Restore` 를 seq 별 fold 로 재작성(NewView/ViewChange 경계, 체크포인트 필터, `C+W` 상한 error, 뷰 불일치 Warn), truncateTo = `seq == low`, View 다중 슬롯 복원 핸드오프, `Proposer.RestoredCount` → 토큰 `W − m`, W>1 재시작 거부 제거, `wal_records_since_boundary`. W=1 편차 4번(stale PP 복원 안 함, baseline 결함) + upstream 테스트 1개 `RestartSync(false)` 조정. 전체 스위트 155s | `PipelineDepthMax` |
| 2026-11-05 | 6 | feat/viewchange-multi-inflight | [#7](https://github.com/s-xoxo/SmartBFT/pull/7) | e845b957 | 뷰 체인지 다중 in-flight 복구: `ViewData.in_flight`(필드 6, 4/5 유지), seq 별 A1/A2/B 접두사 판정(`CheckInFlightPrefix`), 접두사 커밋 반복, D1 `clearAbove(newProposalSequence)`, VC-마지막 WAL 복원(InFlightData 만, upstream #748), 복원 등록 검증 5항, 혼합 배포 거부. 수정 2건(재전송 `head` 경쟁, `Batcher.Closed` 경쟁) + 테스트 하네스 교정. 통합 테스트 5개(S1 반복 리더 교체, 뒤처진 리더 L1/L2, 재시작 접합 2종). 전체 스위트 222s | `PipelineDepthMax` |
| 2026-11-05 | — | fix/view-start-race | [#8](https://github.com/s-xoxo/SmartBFT/pull/8) | 18fad70c | 리더 재전송에 자기 prepare 포함(뷰 시작 시 첫 pre-prepare·prepare 유실 → 리더 분리 3-노드에서 연쇄 뷰 체인지 방지). `TestMultiInFlightThenLeaderDisconnect`. 통합 231s, 통합 -race 230s(신규 게이트) | `PipelineDepthMax` (>1 에서만) |
| 2026-12-03 | — | fix/follower-window | [#9](https://github.com/s-xoxo/SmartBFT/pull/9) | 761e7d46 | W>1 전용: 수용 창을 `[low, low+4W]` 로 확장(처리 창 `[low, low+W)` 는 그대로, 그 위는 보관만), 하트비트 sync 임계값을 `ourSeq + 4W < hb.Seq` 로 일반화. 2차 벤치 발견 A(팔로워 탈락 → 리더 정지) 해소: RTT 0 TPS W=2/4/8 15.9k/6.9k/4.7k → 183k/200k/213k. `TestPipelineFollowerBehindKeepsUp`(피어별 지연 `laggingHandler`). 통합 227s, 통합 -race 233s | `PipelineDepthMax` (>1 에서만) |
| 2026-12-03 | 7 | feat/config-barrier | [#10](https://github.com/s-xoxo/SmartBFT/pull/10) | fdfc1d56 | 선택 의존성 `api.PipelineBarrier`. 장벽 제안(재구성, 검증 순번 상승)은 가장 낮은 미전달 순번일 때만 처리하고 전달 전에는 그 위를 처리하지 않는다(P1, P2). 리더는 장벽을 조립하면 토큰을 치워 두고 결정 시 재발급(L1~L4). 대조군: 장벽 없이 깊이 3 에서 재구성 뒤 wrong digest 로 정지. `TestReconfigFlushesPipeline`. 통합 233s, 통합 -race 230s | `PipelineDepthMax` + `Consensus.PipelineBarrier` |
| 2026-12-03 | 8 | feat/api-prev-proposal | [#11](https://github.com/s-xoxo/SmartBFT/pull/11) | f6903d8c | 선택 인터페이스 `api.PipelineAssembler.AssembleProposalAfter`, `api.PipelineVerifier.VerifyProposalAfter`. 깊이 2 이상에서 직전 제안(전달 전일 수 있음)을 조립기와 검증기에 넘긴다. 대조군: 직전 제안 없이 체인 검증을 하면 타이밍에 따라 거부. 요청 예약 수정(제안에 실린 요청만, 깊이 2 이상에서만 예약). 통합 244s, 통합 -race 249s | `PipelineDepthMax` (>1 에서만) |
| 2026-12-03 | 9 | feat/smartbft-pipeline (fabric 포크) | — | 아래 "fabric 포크" 표 | Fabric 의 `Assembler`·`Verifier` 가 `PipelineAssembler`·`PipelineVerifier`·`PipelineBarrier` 를 구현. 깊이 옵션은 orderer.yaml `Consensus` 절(노드 로컬) | `Consensus.PipelineDepthMax` 등 (orderer.yaml) |
| 2026-12-03 | 10 | feat/adaptive-depth | [#12](https://github.com/s-xoxo/SmartBFT/pull/12) | 3985d775 | 리더가 팔로워별 뒤처짐(투표한 가장 높은 순번 기준)을 보고 유효 깊이를 낮췄다가 되돌린다(`DepthGovernor`: lag ≥ W 절반, lag ≤ W/2 +1, 3W 초과 팔로워 무시, 변경 간격 W 결정). 토큰 보류로 집행. 처리량 목표 함수 없음. `TestAdaptiveDepthFollowerBehind`. 통합 244s, 통합 -race 248s | `AdaptiveDepth` (깊이 2 이상에서만) |
| 2026-12-04 | — | fix/adaptive-batch-pipeline | [#13](https://github.com/s-xoxo/SmartBFT/pull/13) | e9bb140a | `BatchTuner` 가 결정을 제안 순번으로 자기 표본과 맞춘다(전에는 마지막 제안 1개만 기억해 W>1 에서 지연이 결정 간격으로 재지고 G2 가 계속 걸렸다). 파라미터 세대: 바뀌기 전에 만든 배치는 G2·성장 규칙의 증거가 아니다. 풀 신호에서 예약된 요청 제외. Fabric 측정(W=4 adaptive 480.9 TPS 대 정적 685.3)의 원인을 찾다 발견. **병합 뒤 재측정에서 Fabric 결과는 그대로다(531.3, 487.0 TPS). 그 느려짐의 주원인은 지연 가드 G2 의 제어 법칙이고 고치지 않았다.** 통합 250s, 통합 -race 242s | `AdaptiveBatch` (깊이 2 이상에서만 달라짐) |
| 2026-12-04 | — | fix/follower-rejoin | [#14](https://github.com/s-xoxo/SmartBFT/pull/14) | ffd0f2d3 | W>1 전용: 뷰가 없는 동안(sync, 뷰 교체) 도착한 pre-prepare 와 투표를 컨트롤러의 `MessageBacklog` 에 보관하고 다음 뷰가 이어받는다. 보관 범위 `catchUpDepth` = 16 × W 순번, 하트비트 즉시 sync 임계값도 같은 값. Fabric 에서 재시작한 팔로워가 부하 중에 합류하지 못하던 결함(baseline 도 같음). `TestPipelineFollowerRejoinsAfterSync`. 통합 250s, 통합 -race 250s | `PipelineDepthMax` (>1 에서만) |
| 2026-12-04 | — | fix/adaptive-batch-guard | [#15](https://github.com/s-xoxo/SmartBFT/pull/15) | adafcdb5 | `BatchTuner` 의 지연 가드 G2 는 풀에 대기 요청이 없을 때만 배치를 줄인다. 대기 요청이 있으면 배치가 커져 라운드가 길어지는 것이 정상이라 가드가 성장을 매번 되돌렸다. `TestTunerLatencyGuardYieldsToBacklog`. 통합 256s, 통합 -race 254s. **rebase 없이 병합**(겹치는 파일 없음, 합친 상태의 게이트는 #16) | `AdaptiveBatch` |
| 2026-12-04 | — | fix/processed-request-memory | [#16](https://github.com/s-xoxo/SmartBFT/pull/16) | 69c93043 | W>1 전용: 요청 풀이 처리한 요청을 최신 1000개에 더해 `RequestForwardTimeout + RequestComplainTimeout` 동안 기억한다. 뒤처진 노드가 전달한 사본이 다시 순서화되던 결함(Fabric 에서 블록의 tx 22~41 % 초과). `TestPoolProcessedMemoryKeepsWhatIsRecent`. 통합 249s, 통합 -race 250s | `PipelineDepthMax` (>1 에서만) |

PR 본문 사본: `docs/pr/`. 게이트 결과는 각 PR 본문과 코멘트에 기록.

병합 후 main d9d36397 전체 게이트 (2026-11-02): `go test ./test -count=1` → `ok 145.490s`.
병합 후 main 323db6b2 전체 게이트 (2026-11-03): `go test ./test -count=1` → `ok 151.084s`.
병합 후 main db03681c 전체 게이트 (2026-11-04): `go test ./test -count=1` → `ok 151.331s`.
병합 후 main aab360af 전체 게이트 (2026-11-04): `go test ./test -count=1` → `ok 155.869s`.
병합 후 main e845b957 전체 게이트 (2026-11-05): `go test ./test -count=1` → `ok 225.997s`.
병합 후 main 18fad70c 전체 게이트 (2026-11-05): `go test ./test -count=1` → `ok 224.292s`.
병합 후 main 761e7d46 전체 게이트 (2026-12-03): `go test ./test -count=1` → `ok 234.585s`.
병합 후 main fdfc1d56 (2026-12-03): 게이트를 통과한 브랜치 트리 6fc3dc2c 와 동일, diff 없음. 재실행 생략.
병합 후 main f6903d8c (2026-12-03): 게이트를 통과한 브랜치 트리 b321cb2d 와 동일, diff 없음. 재실행 생략.
병합 후 main 3985d775 (2026-12-03): 게이트를 통과한 브랜치 트리 037cfa19 와 동일, diff 없음. 재실행 생략.
병합 후 main e9bb140a (2026-12-04): 게이트를 통과한 브랜치 트리 b19fac64 와 동일, diff 없음. 재실행 생략.
병합 후 main e9bb140a 재실행 (2026-12-04, 11라운드 지적): PR #13 은 lint 지적으로 테스트 상수를 바꾼 뒤 통합 스위트를 다시 돌리지 않고 병합했다(규칙 위반). 병합된 main 에서 `go test ./test -count=1` → `ok 246.518s`, `go test -race ./test -count=1` → `ok 243.954s`, DATA RACE 0.
병합 후 main 69c93043 (2026-12-04): 게이트를 통과한 브랜치 `fix/processed-request-memory` 13b97cf9 의 트리와 동일, diff 없음. 재실행 생략.

## fabric 포크

| 날짜 | 내용 |
|---|---|
| 2026-11-02 | baseline 태그 = upstream main 98dc3b24. 변경 없음 |
| 2026-12-03 | 브랜치 `feat/smartbft-pipeline` (origin `s-xoxo/fabric` 에만 push, upstream 에는 올리지 않음). `5275b30ac3` SmartBFT 포크 f6903d8c 로 replace + vendor, `686bc74d81` in-flight 블록 뒤 조립·검증과 config 블록 barrier, 깊이 옵션. [feat-fabric-pipeline.md](pr/feat-fabric-pipeline.md) |
| 2026-12-03 | `528d5ed991` SmartBFT 포크 3985d775 (PR #12), `69dccf947a` `Consensus.AdaptiveDepth` 옵션. 측정 전용 브랜치 `exp/w1-resend` `e5e6e72a04` (깊이 1 에서 재전송만 켠 빌드, 병합 대상 아님) |
| 2026-12-04 | `710084e762` SmartBFT 포크 e9bb140a (PR #13). `go test ./orderer/consensus/smartbft/ -count=1` ok 103.5 s |
| 2026-12-04 | `523f5eee5b` SmartBFT 포크 69c93043 (PR #14, #15, #16). origin `s-xoxo/fabric` 에만 push. 측정 이미지 `fix` |

## 다음

- 3 `feat/adaptive-batch`, 4 `feat/pipeline-window` — 상세 설계 문서 작성 완료 (`docs/notes/design-adaptive-batch.md`, `docs/notes/design-pipeline-window.md`, 2026-11-02). 리뷰어 결정 반영 완료 (`docs/notes/decisions-2026-11-02.md`). feat 3 병합 완료 (2026-11-02). feat 4 병합 완료 (2026-11-03, #4).
- 다음: 5 `feat/state-wal-window` (WAL 다중 in-flight 복원, W>1 재시작 거부 해제), 6 `feat/viewchange-multi-inflight` (ViewData 다중 in-flight, D1). 7 `feat/adaptive-depth` 는 feat 4 벤치 결과 뒤에 설계.
- 2026-11-04 병합 후 리뷰 반영 (`docs/notes/decisions-2026-11-04.md`): R8 기록, D1 코드 확인(InFlightData 는 뷰 체인지 경로에서 미삭제 → feat 6 에 `clearAbove(low)`), feat 5 결정(슬롯별 WAL 레코드 + 경계 이후 전부 복원, truncate = low 슬롯 커밋 시, 복원 토큰 `W − restored`, 병합 기준 = 다중 in-flight 재시작 복원 테스트). 순서 feat 5 → 6 고정.
- 2026-11-04 1차 벤치 (`bench/`, `results/2026-11-04-first-trend/`): RTT 50/100 ms 에서 TPS 가 W 에 선형(W=8, K=1024 에서 8×). Deliver 소요 ≈ 0.1 % → Decide 블로킹은 병목 아님. RTT 0 셀은 CPU 경합으로 무효.
- 2026-11-04 4라운드 (`docs/notes/decisions-2026-11-04.md` 4라운드): D1 승인 — `clearAbove` 는 `changeView` 인자 `newProposalSequence`(sync 뒤 새 low) 를 쓰고 feat 6 에 `TestInFlightClearedAfterSyncAndViewChange` 추가; 논문 구현 장 단락 초안("암묵적 단일 in-flight 불변식"); 재전송 Warn 은 `fix/pipeline-resend-noise` PR #5 로 병합(브랜치 정책에 `fix/` 추가); feat 5 `Restore` 에 체크포인트 필터(`seq ≤ Checkpoint` 버림). **feat 5 설계 문서 `docs/notes/design-state-wal-window.md` 작성 완료 → 리뷰 대기** (열린 질문 5개). feat 6 은 D1·sync 순서 포함 설계 리뷰 1회 더.
- 2026-11-04 feat 5 설계 승인(5라운드) → 구현·병합 (PR #6, aab360af). 결정 ①~⑤ 반영(`design-state-wal-window.md` §12). baseline 재현 `results/2026-11-04-baseline-stale-restore/`: stale PP 복원 결함 **재현됨**, 뷰 체인지 없음 → upstream 이슈 [#752](https://github.com/hyperledger/SmartBFT/issues/752) 게시(2026-11-04; upstream main f55a7d12 재현 확인, #739 의도 확인). feat 6 `feat/viewchange-multi-inflight` 설계 문서 작성 완료 (`docs/notes/design-viewchange-multi-inflight.md`: D1 `clearAbove(newProposalSequence)` + sync 순서 테스트, seq 별 A1/A2/B 접두사 규칙·커밋 반복, proto `repeated in_flight = 6`, 뒤처진 리더 테스트, feat 5 접합부 코드 위치, upstream #748 조화 메모) → 2026-11-05 설계 리뷰 1차 반영(§14–15: S1/S2/S3 ↔ Lemma ↔ 코드 분기, 단일 경계 원칙 표 + 뷰 체인지 중 재시작 테스트, 뒤처진 리더 테스트 4종, 복원 슬롯 등록 검증 5항, 혼합 배포 거부) → **결정 요청 2건(S2 문구, #748 포함) 대기**.
- 2026-11-05 feat 6 구현·병합 (PR #7, e845b957). 설계 §16 결정 2건 반영, 병합 기준 전부 충족(§14 체크리스트 5 + L3 + #748 테스트 + 혼합 배포 거부). 구현 중 발견·수정: `resendPrePrepares` 와 `Batcher.Closed` 의 데이터 레이스(PR #4·#5 잔존), 테스트 하네스 2건(송신 측 commit 보류 경합, 뷰 시작 시 첫 pre-prepare·prepare 유실 — baseline 구조, §17 기록, 후속 후보). 다음: feat 7 `feat/adaptive-depth` 설계(벤치 2차 후), 또는 feat 8 `feat/config-barrier`.
- 2026-11-05 2차 벤치 완료(`results/2026-11-05-second-bench/`, 하네스 `bench/cmd/{node,matrix}`): 정상 셀은 1차 재현, p99 ~1/W. 발견 A 팔로워 탈락(W>1, 수용 창이 팔로워 low 기준 → 2 이상 뒤처지면 PP 폐기·sync 루프), 발견 B W=1 리더 크래시 복구 30.6 s(뷰 시작 경쟁, baseline) vs W=4 2.68 s. 결정 요청 3건(decisions 노트).
- 2026-11-05 9라운드: `fix/view-start-race` 병합(PR #8, 18fad70c). 다음: **2차 벤치**(프로세스 분리, p50/p99, W∈{1,2,4,8}×RTT∈{0,50,100,200}, 리더 크래시 복구 1셀) → feat 7 config-barrier → 8 api-prev-proposal → 9 fabric verifier → Fabric+netem+Caliper 1차 → adaptive-batch 조정 → 10 adaptive-depth.
- feat 4 가 남긴 한계(브랜치 5/6/8 범위; W>1 in-flight 재시작 error 는 feat 5 로 해소; 뷰 체인지 1건 복구는 feat 6 으로 해소): 뷰 체인지는 최저 in-flight 1건만 복구, config barrier 미구현. 재전송 틱 = 하트비트 주기(6 s)로 netem 손실 실험에서 p99 에 드러날 수 있음 — gap-triggered 재전송은 후속 후보.
- 2026-12-03 10라운드 뒤 자율 진행(선택 목록 [docs/notes/decisions-2026-12-03.md](notes/decisions-2026-12-03.md)): `fix/follower-window` 병합(PR #9). **3차 벤치** [results/2026-12-03-third-bench](../results/2026-12-03-third-bench/README.md): 발견 A 해소(RTT 0 TPS 132k → 225k, RTT 50~200 전 셀 sync 0), 발견 B 는 baseline·upstream·포크 W=1 공통(9회 중 6회 35 s 안 미복구, 포크 W=4 는 2.6~2.9 s), N=4/7/10 에서 RTT 10 ms 이상은 W=16 까지 선형 → **adaptive-depth 목적을 "팔로워 뒤처짐 완화" 로 축소**. 발견 B upstream 보고: [hyperledger/SmartBFT#810 코멘트](https://github.com/hyperledger/SmartBFT/issues/810#issuecomment-7377295677), 재현 기록 [results/2026-12-03-view-start-race](../results/2026-12-03-view-start-race/README.md).
- 2026-12-03~04 자율 진행 2부. `feat/config-barrier`(PR #10), `feat/api-prev-proposal`(PR #11), `feat/adaptive-depth`(PR #12, 3985d775), Fabric 포크 `feat/smartbft-pipeline`, **Fabric + netem + Caliper 1차 측정** [results/2026-12-03-fabric-first](../results/2026-12-03-fabric-first/README.md):
  - 정상 구간(run 2): RTT 20/50/100 ms 에서 W=4 가 baseline 의 2.54× / 3.77× / 4.18× (615.6, 410.6, 233.7 TPS), W=2 는 1.87× / 2.05× / 2.12×. RTT 0 은 W 와 무관하게 호스트 상한(약 580 TPS). run 1 의 RTT>0 셀은 gRPC 창 아티팩트(연결 뒤에 netem 추가)로 무효, 원인 확인 뒤 재측정.
  - 리더 크래시(RTT 20): baseline 공백 31.8 s, 117.8 s(실패 439). 재전송만 켠 W=1 은 10.6 s, W=4 는 9.4–9.6 s.
  - 팔로워 크래시: W=1 빌드는 4회 모두 약 11.4 s 공백, W=4 는 3회 모두 0.3 s 이하. 메커니즘은 Fabric cluster comm 쪽이고 확정하지 못했다. 프로토콜 성질로 주장하지 않는다.
  - 열린 문제: 재시작한 팔로워가 전부하의 W=4 에서 합의로 합류하지 못한다(3/3, sync 로만 따라옴). baseline 도 3회 중 1회.
  - 발견: 뒤처진 orderer 가 전달한 요청이 리더의 처리 완료 ID 창(1000개)을 지나 **중복 순서화**된다(처리량 590 tx/s 이상에서 블록의 tx 가 22–41 % 초과). upstream 한계, 문서화만.
  - adaptive depth: Fabric 에서 이득을 보인 셀이 없다(탈락을 늦출 뿐 막지 못함, 따라올 수 있는 팔로워에서는 약 7 % 비용). 기본 off 유지.
  - adaptive batch: W=4 포화 부하에서 정적 배치에 뒤진다. PR #13 으로 표본 대응 결함을 고쳤으나 결과는 같고, 진단 셀로 G2 제어 법칙이 원인임을 확인. 두 번째 수정은 하지 않음([fix-adaptive-batch-pipeline.md](pr/fix-adaptive-batch-pipeline.md)).
  - upstream 동기화: 병합하지 않음. 충돌 목록과 선결 사항 [upstream-sync-2026-12-03.md](notes/upstream-sync-2026-12-03.md).
- (2026-12-03 시점) 남은 후속 후보: ① G2 재설계(기준 지연, 백로그 조건) ② 재시작 팔로워 합류(전부하 W>1) ③ 팔로워 크래시 공백의 메커니즘 규명 ④ 처리 완료 ID 창과 전달 타임아웃의 관계(upstream 보고 여부) ⑤ `sync/` upstream 병합 설계 ⑥ 다중 호스트에서 재측정(단일 호스트 상한 약 60–64 blocks/s 제거), 셀당 반복 수 확대.
- 2026-12-04 "완전히 구축" 지시 뒤(결정 [decisions-2026-12-04.md](notes/decisions-2026-12-04.md) 끝 절, 측정 [results/2026-12-04-fabric-second](../results/2026-12-04-fabric-second/README.md) B 부). 위 "남은 후속 후보" 중 ①②④ 를 고쳐 병합(PR #14, #15, #16)하고 Fabric 이미지 `fix`(fabric `523f5eee5b`)로 다시 쟀다.
  - 재시작 팔로워 합류(RTT 20, W=4): 재시작한 orderer 가 합의로 받은 블록이 4470/4470, 1625/1625, 2714/2714 (수정 전 1534/4930, 521/1631, 865/2713). sync 진입 4, 4, 2 회(수정 전 124, 110, 156).
  - adaptive batch(W=4 포화): 702.1, 696.7 TPS, 정적 배치 713.4, 622.8 (수정 전 487.0~531.3). 정적 배치를 이긴다고 주장하지 않는다. 뒤지지 않게 됐다.
  - 중복 순서화: 모든 셀에서 0 (수정 전 최대 7,179).
  - 정상 구간(수정 전 이미지 `pipe` 와 번갈아 4회씩): W=1 중앙값 pipe 233.4, fix 220.1. W=4 중앙값 pipe 580.8, fix 596.7. 깊이 1 의 코드 경로는 두 이미지가 같고, 이 측정으로 보이는 회귀는 없다. 첫 묶음의 `fix` 셀 3개(212.0, 206.6, 433.4)가 낮은 것은 호스트(또는 Docker VM) 전체가 잠깐씩 멈춰 합의 라운드가 늘어났기 때문이다(리더의 0.15 s 넘는 틈 11, 11, 24개, 같은 초에 피어 커밋도 지연). "부하 쪽 멈춤" 이라던 앞의 기록은 틀렸다. 호스트 10코어를 쓰는 프로세스를 띄워 같은 증상을 재현했다(한가할 때 240.1, 233.3 TPS, 바쁠 때 64.9, 53.0). 첫 묶음의 멈춤이 무엇 때문이었는지는 상관(그 시간대의 화면 조작)까지만 확인했다. 이 세션의 빌드·테스트는 그 시간에 돌지 않았다.
  - 고치지 않은 한계: 계속 느린 팔로워(왕복 +200 ms)는 2회 중 1회 탈락했다(합의 블록 14/1909). baseline 도 탈락한다. 원인(B4): 부하 시작 때 pre-prepare 가 0.35 → 0.94 s 까지 늦어져 4W=16 순번 밖의 투표를 보고 sync 로 간다. 지연된 링크에서 sync 한 번이 약 4.7 s(높이 조회 1.11 s + 재연결 0.67 s + 블록 수신 + 0.22 s)인데 초당 50블록의 클러스터는 보관 범위 64 순번을 1.28 s 에 지나므로 끝날 때마다 177~370 순번 뒤다. "2회 중 1회" 는 피어가 고른 블록 출처가 갈랐다(피어가 orderer4 에서 받으면 닫힌 루프 부하가 멈춰 복귀한다). 피어가 빠른 orderer 에서 받으면 매번 탈락한다고 보아야 한다. 죽은 orderer 의 주소가 사라질 때의 약 11 s 정지는 Fabric cluster comm 쪽이다.
  - 무효 셀: `fix-rejoin-rate300-w4` 는 같은 호스트에서 테스트가 돌던 중에 쟀다. README 에 무효로 적고 다시 쟀다. `fix-rtt20-w1`, `fix-rtt20-w4`, `fix-rtt100-w4` 도 같은 이유로 무효라고 적었으나 틀렸다(게이트는 그 셀들이 끝난 뒤 시작했다). 이 셋이 낮은 것은 위의 호스트 멈춤이다.
  - 규칙 위반 기록: PR #15 는 #14 병합 뒤 rebase 하지 않고 병합했다(강제 push 가 거부됐고 우회하지 않았다). 병합된 main 69c93043 의 트리는 게이트를 통과한 `fix/processed-request-memory` 13b97cf9 와 같다.
  - upstream 동기화: 브랜치 `sync/upstream-fb0b9446` `4c8009aa`, draft PR [#17](https://github.com/s-xoxo/SmartBFT/pull/17). 빌드·vet·lint·mockery·단위 -race·통합 -race 통과, 통합 스위트는 4회 중 1회 실패(히스토그램 테스트의 view-change 57개, 손대지 않은 upstream 은 7회 모두 54개, 원인 미확정). **병합하지 않았다.** 이유와 선결 사항은 [sync-upstream-fb0b9446.md](pr/sync-upstream-fb0b9446.md).
  - 다중 호스트 측정: 이 장비(노트북 1대, Docker Desktop 의 VM 하나)에서는 할 수 없다. 하지 않았다. orderer 마다 따로 된 장비 4대 이상과 실제 네트워크가 필요하다. 호스트 멈춤이 셀 사이 편차의 큰 부분이라는 것(B5)이 다중 호스트가 필요한 직접 근거다.
  - 논문 기여도 검토(2026-12-04): [notes/review-2026-12-04/README.md](notes/review-2026-12-04/README.md). 판정은 "현재 상태는 공학적 개선이고 새로운 BFT 합의 프로토콜 연구로 주장할 수 없다". 코드 읽기로 찾은 안전성 반례 후보(상위 순번 commit 서명 뒤 view change 에서 폐기)는 실행으로 재현하지 않았다. 우선순위 1번이다.
- 구조 문제 수정(2026-12-04, 리뷰에서 찾은 것):
  - 커밋 서명 순서: PR [#18](https://github.com/s-xoxo/SmartBFT/pull/18) 병합 `12c871f7`. 창 안의 아래 시퀀스가 모두 prepared 된 뒤에만 커밋에 서명한다. 리뷰의 반례 후보를 통합 테스트로 실행해 확인했다: `main`(69c93043)에서 시퀀스 2 에 커밋 정족수를 가진 제안이 둘 생긴다. 수정 뒤에는 하나다. 배달이 갈리는 경로는 재현하지 못했다. 처리량 비율 0.998~1.016([결과](../results/2026-12-04-commit-order/README.md)). [fix-commit-sign-order.md](pr/fix-commit-sign-order.md).
- 남은 후속 후보(2026-12-04 갱신): ① upstream 동기화 PR 병합 — 선결: 대조군 태그 `baseline-2`(fb0b9446) 와 새 baseline 이미지, 리더 크래시 셀 재측정, `AddAhead` 와 깊이 2 이상 carried prefix 의 통합 테스트 ② 계속 느린 팔로워의 탈락(baseline 과 공통, adaptive depth 로는 막지 못함) — 원인은 밝혔다: sync 가 목표 높이를 한 번만 정하고 연결을 새로 맺는다. 후보: 범위 안에 들 때까지 이어 받기, 연결 재사용, 보관 범위 확대 ③ 다중 호스트 재측정(단일 호스트 상한 약 700 tx/s, 60~64 blocks/s 제거)과 셀당 반복 수 확대 ④ (원인 확인: 호스트 멈춤, 다중 호스트에서 없어지는지 확인 필요) ⑤ 팔로워 크래시 뒤 약 11 s 정지(Fabric cluster comm) 의 메커니즘 ⑥ 검토 문서의 안전성 반례 후보 재현과 해소(규칙 R1), 기계 검증 모델.
