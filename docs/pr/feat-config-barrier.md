# feat/config-barrier — 설정 제안은 혼자 결정한다 (장벽)

- 브랜치: `feat/config-barrier` (base `main` = `761e7d46`, PR #9 포함)
- 커밋: `pipeline: decide a barrier proposal alone` (`6fc3dc2c`)
- 배경: 파이프라인에서는 순번 n+1 의 제안이 n 이 전달되기 전에 조립되고 검증된다. n 의 전달이 그 뒤 제안의 조립이나 검증 방식을 바꾸면(검증 순번 상승, 재구성) 노드마다 판정이 갈린다. Fabric 의 config 블록이 정확히 이 경우다(`docs/notes/fabric-verifier.md`).

## 무엇을

- `pkg/api`: 선택 의존성 `PipelineBarrier{ IsBarrier(proposal) bool }`, `Consensus.PipelineBarrier` 로 주입. nil 이거나 깊이 1 이면 호출되지 않는다.
- 뷰(모든 노드), `internal/bft/view.go`:
  - P1: 장벽 제안은 가장 낮은 미전달 순번일 때만 처리한다(WAL 기록, prepare 송신).
  - P2: 장벽이 전달되기 전에는 그 위 순번을 처리하지 않는다. 먼저 도착한 메시지는 슬롯에 보관만 한다.
- 리더, `internal/bft/controller.go`:
  - L1: 장벽을 조립하면 제안 직전에 창의 토큰을 치워 둔다(park).
  - L2: 장벽이 결정되면 치워 둔 토큰을 다시 발급한다.
  - L3: 뷰가 WAL 에서 장벽을 복원했으면(`Proposer.BarrierRestored()`) 시작 토큰도 치워 둔다.
  - L4: 이전 뷰의 장벽 결정은 현재 뷰의 토큰을 풀지 않는다.
- 리더 재전송은 이미 처리한(기록하고 방송한) pre-prepare 만 다시 보낸다(`slot.phase == slotProposed`). 창에서 기다리는 것은 아직 방송된 적이 없다.

## 안전성

정직한 노드에서 장벽이 in-flight 이면 그것이 유일한 in-flight 제안이다. 따라서 WAL 복원, 뷰 체인지, 재구성은 깊이 1 일 때와 같은 상태를 본다. 메시지 형식과 WAL 레코드는 바뀌지 않는다. 판정은 제안 내용만으로 내려야 하므로(인터페이스 계약) 모든 노드가 같은 답을 낸다.

## 대조군

장벽을 끈 깊이 3 실행(`results/2026-12-03-config-barrier-control/`): 재구성 뒤 두 순번의 prepare 와 commit 을 팔로워가 wrong digest 로 거부하고 클러스터가 멈췄다. 장벽을 켜면 같은 시나리오가 거부와 뷰 체인지 없이 끝난다.

## W=1 동일성

깊이 1 이면 `barrierEnabled()` 가 false 라 판정 함수가 불리지 않고 토큰 경로도 원문과 같다. `TestViewBarrierIgnoredWithDepthOne`, `TestControllerBarrierIgnoredWithDepthOneOrWithoutDetector`, `TestMessageHistogramMatchesBaseline` 통과.

## 테스트

- 단위(뷰): `TestViewFollowerProcessesBarrierAlone`, `TestViewLeaderHoldsBarrierUntilLowest`, `TestViewRestoredBarrierHoldsTheWindow`, `TestViewBarrierIgnoredWithDepthOne`.
- 단위(컨트롤러): `TestControllerParksTokensBehindBarrier`, `TestControllerBarrierOfPreviousViewReleasesNothing`, `TestControllerParksStartTokensBehindRestoredBarrier`, `TestControllerBarrierIgnoredWithDepthOneOrWithoutDetector`.
- 통합: `TestReconfigFlushesPipeline`. 깊이 3 에서 제안 두 개가 in-flight 인 동안 제출한 재구성이 그 둘 뒤, 이후 제안 앞에서 모든 노드에 같은 순서로 처리된다. 거부 0, 뷰 체인지 0.

## 게이트

```
go build ./... && go vet ./...                      ok
golangci-lint run ./...                              0 issues
mockery 재생성                                        drift 없음
go test -count 1 -race ./...                         ok
go test ./test/ -count=1                             ok 232.631s
go test -race ./test/ -count=1                       ok 230.450s (DATA RACE 0)
```

## 플래그

`PipelineDepthMax` 와 `Consensus.PipelineBarrier`. 깊이 1(기본)이거나 의존성이 nil 이면 변경 없음.

## 참고

설계 `docs/notes/design-config-barrier.md`, Fabric 분석 `docs/notes/fabric-verifier.md`, 선택 근거 `docs/notes/decisions-2026-12-03.md` 5번, 대조군 `results/2026-12-03-config-barrier-control/`.
