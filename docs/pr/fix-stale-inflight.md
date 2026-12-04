# fix/stale-inflight — 뒤처진 기록, 넘겨받은 제안의 검증, 깊이 조절의 f 내성

- PR: [#20](https://github.com/s-xoxo/SmartBFT/pull/20), 병합 `e40982c6`
- 브랜치: `fix/stale-inflight` (base `main` = `9a5d5275`)
- 커밋: `c19f10fd`
- 플래그: 새 플래그 없음. 1~3 은 `PipelineDepthMax > 1` 에서만, 4 는 `AdaptiveDepth` 가 켜져 있을 때만 동작이 달라진다(둘 다 기본은 꺼짐).
- 발견 경위: PR #19 를 리뷰하며 코드를 읽어 찾았다(1, 2), 리뷰 [03](../notes/review-2026-12-04/03-viewchange-safety.md)·[04](../notes/review-2026-12-04/04-wal-recovery.md)·[05](../notes/review-2026-12-04/05-adaptive-control.md)(3, 4).
  **1, 2 의 결함은 실행으로 재현하지 않았다.** 논증은 [safety-argument-2026-12-04.md](../notes/safety-argument-2026-12-04.md).

## 결함과 수정

| | 결함 | 수정 |
|---|---|---|
| 1 | PR #19 뒤로 sync 는 진행 중이던 기록을 지우지 않는다. 그래서 다른 앞 블록 위에 만들어진 낡은 기록이 남아, Byzantine 노드가 동조하면 뷰 체인지가 서로 다른 뷰의 제안을 한 접두부로 묶어 넘길 수 있다. 합의는 유지되지만 앞 블록을 잇지 않는 제안이 결정된다(Fabric 에서는 원장 추가 실패) | 시퀀스 s 가 결정되면 s 위의 기록 중 결정된 제안보다 낮은 뷰의 것을 지운다. 자기가 s 에 가진 기록이 결정과 다르면 그 기록과 같은 뷰의 것도 지운다. `InFlightData.forgetStale` |
| 2 | 뷰 체인지는 넘겨받은 제안을 검증하지 않고 커밋한다 | 커밋 전에 `Verifier.VerifyProposal` 로 자기 마지막 결정을 잇는지 확인한다. 실패하면 경고를 남기고 뷰를 바꾸지 않는다. `ViewChanger.followsLastDecision` |
| 3 | 재시작한 노드가 WAL 에서 복원한 슬롯을, 번호가 더 높은 뷰를 시작할 때도 그 뷰의 슬롯으로 쓴다 | 더 높은 뷰를 시작할 때는 복원한 슬롯을 뷰에서 뺀다. 기록은 `InFlightData` 에 남아 뷰 체인지에 보고된다. `ProposalMaker.dropRestoredOfEarlierView` |
| 4 | 깊이 조절이 가장 뒤처진 팔로워를 본다. 투표를 늦추는 노드 하나가 클러스터 전체의 깊이를 1 까지 낮출 수 있다(f=1 성능 공격) | 가장 뒤처진 f 개를 빼고 본다. `View.updateFollowerLag` |

## 4 의 결과: N = 3f+1, 3f+2 에서는 깊이를 낮추지 않는다

f 개를 빼면 남는 팔로워는 정족수가 기다리는 노드들뿐이라 lag 이 항상 0 이다. 깊이 조절은 N = 3f+3(예: 6노드)이거나 f 개
넘게 뒤처질 때만 움직인다. 즉 **4노드 구성에서 adaptive depth 는 이제 아무 일도 하지 않는다.** 느린 팔로워와 고장 난
팔로워를 구별할 방법이 없으므로, 공격을 막으면 기능도 같이 사라진다. 이전의 adaptive depth 측정(N=4)은 이 변경 전의
것이다.

## 깊이 1 동일성

1~3 은 `depth() > 1`(또는 `KeepEvidence`, `PipelineDepth > 1`) 조건 안에 있다. 깊이 1 에서는 지우기, 검증, 슬롯 빼기가
일어나지 않는다. 단위 테스트의 깊이 1 하위 테스트가 확인한다. 4 는 `AdaptiveDepth` 가 깊이 1 에서 효과가 없으므로 해당
없다. 메시지 형식과 WAL 레코드는 바뀌지 않는다.

## 테스트

| 테스트 | 확인하는 것 |
|---|---|
| `TestInFlightForgetStale` (단위) | 낮은 뷰의 기록을 지운다. 같은 뷰·높은 뷰는 남긴다. 자기 기록이 결정과 다르면 그 뷰의 것도 지운다. 깊이 1 은 지우지 않는다 |
| `TestControllerForgetsStaleInFlightOnDecision` (단위) | 결정 때 지운다(깊이 2). 깊이 1 은 그대로 |
| `TestViewChangerVerifiesCarriedProposal` (단위) | 검증에 실패한 제안은 커밋하지 않는다(깊이 2, 검증 1회). 깊이 1 은 검증 없이 전과 같다 |
| `TestProposerDropsRestoredOfEarlierView` (단위) | 같은 뷰는 복원 슬롯 2개로 시작, 더 높은 뷰는 0개로 시작하고 기록은 남는다 |
| `TestViewFollowerLag` (단위, 다시 씀) | 6노드: 투표 안 하는 노드 하나는 빠지고 다음으로 뒤처진 노드의 lag 을 본다. 4노드: 팔로워 하나로는 lag 이 생기지 않는다 |
| `TestAdaptiveDepthOneFollowerBehind` (통합, `TestAdaptiveDepthFollowerBehind` 대체) | 4노드 W=4 에서 노드 4 가 8 시퀀스 뒤처져도 어느 노드도 깊이를 바꾸지 않고, 기록이 같고, 노드 4 는 sync 하지 않는다 |

1, 2 의 통합 시나리오는 없다(Byzantine 보고가 필요하다). 6노드 통합 테스트도 없다(테스트 클러스터가 4노드 고정).

## 게이트

`fix/stale-inflight` 에서 2026-12-04 실행.

| 게이트 | 결과 |
|---|---|
| `go build ./... && go vet ./...` | ok |
| `golangci-lint run ./...` | 0 issues |
| mockery 재생성 | drift 없음 |
| `go test -count 1 -race ./...` (internal, pkg, examples) | ok |
| `go test ./test/ -count=1` | ok 266.804s |
| `go test -race ./test/ -count=1` | 5회 중 4회 ok (275.591s, 273.453s, 267.405s, 275.926s), 1회 FAIL (275.487s) |

통합 `-race` 의 실패 1회는 어느 테스트인지 알 수 없다. 게이트 스크립트가 출력의 끝 15줄만 남겼고, 남은 줄에는 실패한
테스트의 이름이 없다(마지막으로 돈 히스토그램 테스트는 실패하지 않았다). 그 뒤 전체 스위트를 4회, 파이프라인 통합 테스트만
4회(`-count=4`, 537.7s) `-race` 로 돌려 모두 통과했다. `main` 에서 같은 빈도로 실패하는지는 재지 않았다.

## 남은 것

- 통합 `-race` 가 5회 중 1회 실패했고 원인을 모른다.
- 1, 2 가 막는 실행은 재현하지 않았고 모델 검사 범위 밖이다(모델에 체인 관계가 없다).
- 2 에서 검증이 실패하면 그 뷰 체인지는 끝나지 않고 다음 뷰로 넘어간다. 안전 쪽 선택이다.
- 3 은 깊이 1 에서는 그대로다(baseline 과 같은 동작).
- 깊이 조절은 4노드에서 효과가 없다(위). 6노드 측정은 하지 않았다.
