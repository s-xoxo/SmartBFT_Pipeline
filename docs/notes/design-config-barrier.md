# design — `feat/config-barrier` (브랜치 7) 설계

- 날짜: 2026-12-03
- 대상 커밋: SmartBFT 포크 main `761e7d46` (PR #9 `fix/follower-window` 병합 직후)
- 선행 노트: [fabric-verifier](fabric-verifier.md) "설정 블록 배리어가 필요한 정확한 이유" · [design-pipeline-window](design-pipeline-window.md) §3 §6 (R1–R7) · [design-state-wal-window](design-state-wal-window.md) · [design-viewchange-multi-inflight](design-viewchange-multi-inflight.md)
- 플래그: `Consensus.PipelineBarrier` (선택 의존성, 기본 nil) 와 `Configuration.PipelineDepthMax`. 둘 중 하나라도 기본값이면 (nil 또는 W=1) 배리어 코드는 실행되지 않고 콜백도 호출되지 않는다.

## 1. 문제

W>1 이면 제안 n 이 전달되기 전에 n+1 이 조립, 검증된다. 제안 n 의 전달이 "그 뒤 제안의 조립과 검증 방식"을 바꾸는 경우 이 선행 처리가 깨진다.

| 경우 | 깨지는 것 |
|---|---|
| 검증 시퀀스 증가 (Fabric: 설정 블록이 `Sequence()` 를 올림) | n+1 이 옛 `VerificationSequence` 로 조립됨. n 전달 전에 검증한 노드는 통과, 전달 후에 검증한 노드는 `view.go` 의 "Expected verification sequence" 로 거부. 노드마다 판정이 갈린다 |
| `Reconfig.InLatestDecision` | `Consensus.reconfig` 가 컴포넌트를 전부 재생성. 리더의 새 컨트롤러는 n+1 부터 다시 제안하는데 팔로워 WAL 에는 옛 n+1 이 기록되어 있다. 같은 시퀀스에 서로 다른 제안이 생긴다 |
| Fabric LastConfig 검사, 번들 교체 | n+1 헤더의 LastConfig 와 tx 유효성이 n 전달 전후로 달라진다 |

대조 실험 (2026-12-03, 이 브랜치 코드에서 테스트 앱의 `IsBarrier` 만 끔, W=3, 검증 시퀀스를 올리는 reconfig 를 시퀀스 3 에 제안): 리더가 reconfig 전달 전에 시퀀스 4, 5 를 제안했고 reconfig 후 재생성된 컨트롤러가 4, 5, 6 을 다른 내용으로 다시 제안했다. 팔로워는 "Got wrong digest at processPrepares/processCommits" 를 반복했고 노드 1 은 60 초 동안 6 건 중 3 건만 전달했다. 로그: [results/2026-12-03-config-barrier-control](../../results/2026-12-03-config-barrier-control/README.md).

## 2. 신호: 선택 콜백 인터페이스

```go
// pkg/api
type PipelineBarrier interface {
	IsBarrier(proposal bft.Proposal) bool
}
```

- `Consensus.PipelineBarrier` 선택 필드 (`MembershipNotifier` 와 같은 방식). `ProposalMaker.Barrier` → `View.Barrier`, `Controller.Barrier` 로 전달.
- proto 와 WAL 레코드를 바꾸지 않는다. 제안 자체에서 판정하므로 메시지에 플래그를 실을 필요가 없고, 비잔틴 리더가 플래그를 거짓으로 실을 여지도 없다.
- 요구 조건: 제안만의 순수 함수 (모든 정직한 노드가 같은 답), 여러 고루틴에서 호출 가능.
- Fabric (feat 9): `protoutil.IsConfigBlock(ProposalToBlock(p))`. 판정 기준은 "Reconfig 인가"가 아니라 "설정 블록인가" (Reconfig 가 아닌 설정 블록도 `Sequence()` 와 LastConfig 를 바꾼다).

## 3. 규칙

모든 노드의 뷰 (`View.stepWindow`):

- **P1**: 배리어 제안은 자기 시퀀스가 low (전달 안 된 최저 시퀀스) 일 때만 처리한다. 처리 = 검증, WAL 기록, prepare 송신, 리더라면 pre-prepare 브로드캐스트. 그 전에는 pre-prepare 와 표를 슬롯에 보관만 한다 (거부하지 않음).
- **P2**: 전달되지 않은 배리어 위의 시퀀스는 처리하지 않는다.

리더의 컨트롤러:

- **L1**: 조립한 제안이 배리어면 `view.Propose` 전에 표시 (`barrierView`). 이후 그 뷰의 토큰은 `propose()` 첫머리에서 배치를 만들지 않고 보관 (`parkedTokens++`).
- **L2**: 그 배리어의 결정이 `decide` 의 R2 지점에 오면 `1 + parkedTokens` 개를 다시 발급하고 표시를 지운다.
- **L3**: `startView` 가 표시를 지운다. 토큰과 결정은 뷰 객체로 대조하므로 이전 뷰의 표시는 무해하다.
- **L4**: 뷰가 배리어를 WAL 에서 복원했으면 (`Proposer.BarrierRestored()`) R1 토큰 `W − restored` 개를 발급하지 않고 보관한다.

불변식: `len(tokens) + in flight + parked == W`.

리더는 배리어를 창이 비기를 기다리지 않고 바로 제안한다. 리더 자신의 뷰가 P1 로 붙들고 있다가 low 가 되면 기록하고 브로드캐스트한다. 그래서 컨트롤러에는 "창 비우기" 대기 로직이 없다.

## 4. 귀결

**정직한 노드에서 진행 중인 배리어는 유일한 진행 중 제안이다.** 아래 (P1) 는 모두 전달됐고 위 (P2) 는 처리되지 않았다. 따라서

- WAL: 배리어의 `ProposedRecord` 는 항상 최저 시퀀스로 기록된다 (truncate=true). 복원 집합은 배리어 하나.
- 뷰 체인지: ViewData 의 in-flight 는 배리어 하나. 기준선의 단일 in-flight 커밋 경로를 그대로 탄다. 뷰 체인저의 in-flight 뷰에는 `Barrier` 를 넘기지 않는다.
- Reconfig: 재생성 시점에 버려지는 진행 중 제안이 없다.
- 배리어 위에 보관만 되던 pre-prepare 는 기록된 적이 없으므로 뷰가 바뀌면 사라지고, 요청은 풀에 남아 다음 뷰가 다시 제안한다.

비잔틴 리더가 배리어 위에 제안을 보내도 정직한 팔로워는 배리어 전달 후에 검증하므로 판정이 갈리지 않는다. 옛 검증 시퀀스면 전원이 거부하고 뷰 체인지로 간다.

## 5. 부수 변경: `resendPrePrepares`

재전송 대상을 `slotProposed` 로 좁혔다. 이전 조건 `prePrepare != nil && phase < slotPrepared` 는 아직 처리되지 않은 (`slotEmpty`) 리더 자신의 pre-prepare 도 포함해, WAL 기록 전이거나 배리어로 붙들린 제안이 재전송으로 먼저 나갈 수 있었다. W=1 은 재전송 자체가 없어 무관.

## 6. W=1 동일성

- `View.isBarrier`, `Controller.isBarrier` 는 `Barrier == nil || depth <= 1` 이면 콜백 호출 없이 false. 단위 테스트가 호출 횟수 0 을 확인한다.
- 메시지, WAL 레코드, proto 변경 없음. `TestMessageHistogramMatchesBaseline`, WAL 동일성 테스트 그대로 통과해야 한다.

## 7. 테스트

| 테스트 | 확인 |
|---|---|
| `TestViewFollowerProcessesBarrierAlone` | P1, P2. 브로드캐스트 순서, WAL 기록 순서, truncate 플래그 전부 true, 콜백 시퀀스당 1 회 |
| `TestViewLeaderHoldsBarrierUntilLowest` | 리더가 배리어와 그 위를 기록, 브로드캐스트, 재전송하지 않다가 low 가 되면 내보냄 |
| `TestViewRestoredBarrierHoldsTheWindow` | 복원된 배리어, `BarrierRestored()`, 그 위 제안 보류 |
| `TestViewBarrierIgnoredWithDepthOne` | W=1 에서 콜백 0 회 |
| `TestControllerParksTokensBehindBarrier` | L1, L2, 불변식 |
| `TestControllerBarrierOfPreviousViewReleasesNothing` | L3 |
| `TestControllerParksStartTokensBehindRestoredBarrier` | L4 |
| `TestControllerBarrierIgnoredWithDepthOneOrWithoutDetector` | W=1, nil |
| `TestReconfigFlushesPipeline` (통합, W=3) | 커밋을 붙들어 시퀀스 1, 2 가 진행 중일 때 reconfig 가 시퀀스 3 으로 제안됨. 전 노드에서 3 은 2 결정 뒤, 4 는 3 결정 뒤에 처리. 리더는 3 결정 뒤에 4 제안. 거부 0, 뷰 체인지 0, 기록 동일 |

## 8. 남기는 것

- 배리어가 잦으면 (설정 tx 연속) 처리량이 W=1 수준으로 내려간다. 의도된 동작.
- `Proposer` 인터페이스에 `BarrierRestored()` 추가. 목 대상이 아니라 mockery 변화 없음.
