# sync/upstream-fb0b9446 — upstream 의 carried proposal 재설계를 파이프라인 창 아래로 병합

- PR: [#17](https://github.com/s-xoxo/SmartBFT/pull/17) (draft, **병합하지 않음**, 2026-12-04)
- 브랜치: `sync/upstream-fb0b9446` (base `main` = `69c93043`)
- 커밋: `b38c4ddf` upstream `fb0b9446` 병합, `6a9c4d37` 테스트가 기다리는 로그 줄 조정, `d3b49db6` `main` 병합(PR #14~#16),
  `97a57ef0` 다음 뷰의 투표 보관, `4c8009aa` 메시지 히스토그램 기준 재기록
- 플래그: 새 플래그 없음. 깊이 1(기본)의 코드 경로는 upstream `fb0b9446` 의 것이 된다.
- 사전 조사: [upstream-sync-2026-12-03.md](../notes/upstream-sync-2026-12-03.md)

## 무엇을 합쳤나

upstream 은 공통 조상(`32a628d6` = `baseline` 태그) 뒤 33개 커밋으로, 뷰 체인지가 넘겨준 제안(carried proposal)을
다음 뷰에서 다루는 방식을 다시 설계했다. 새 뷰가 넘겨받은 제안을 첫 순번으로 갖고 시작하고, 떠난 뷰로 돌아가지 않으며,
WAL 복원과 상태 전송이 그 제안을 안다. 포크는 같은 자리를 "진행 중인 제안 W 개" 로 일반화해 두었다.

방향: **upstream 구조를 받고 그 위에 포크의 슬롯 목록을 얹는다.** upstream 의 carried 제안 1건은 넘겨받은 접두사의 W=1 경우다.

| 파일 | 푼 방법 |
|---|---|
| `viewchanger.go` | upstream 흐름(`AbortViewAndHold`, `ViewChanged(view, seq, carried)`). 판정은 포크의 `CheckInFlightPrefix`. 포크의 in-flight 뷰는 없앴다 |
| `controller.go` | upstream 의 뷰 전환과 떠난 뷰 기록. 포크의 토큰, 배리어, 깊이 조절, 배치 조절은 그대로. 첫 carried 제안은 upstream 서명 경로로, 접두사의 나머지는 `InFlightData` 로 |
| `view.go` | 포크의 창. carried 제안들이 첫 슬롯이 된다. `publishSequence` 는 upstream |
| `state.go` | 포크의 슬롯 fold 에 upstream 복원 규칙 |
| `util.go` | upstream `ViewSequence`. `InFlightData` 항목은 pre-prepare 된 뷰를 기억 |
| `messages.pb.go` | `buf generate` 로 재생성(포크 `in_flight = 6`, upstream `carried = 3` 과 버전 필드) |
| 테스트 3개 | 양쪽 유지 |

## 병합하면서 고친 것: 다음 뷰의 투표

upstream 병합 뒤 새 뷰는 carried 제안에 pre-prepare 없이 곧바로 투표한다. 노드들이 새 뷰를 같은 순간에 설치하지 않으므로,
늦게 설치한 노드는 아직 옛 뷰일 때 도착한 prepare 를 버린다. 다시 보내는 노드가 없어 그 노드만 뒤에 남는다.
`TestRepeatedLeaderChangesKeepDecisions` 가 4회 중 2회 이렇게 실패했다(로그에서 순번 6 의 prepare 가 "starts view 2" 보다 먼저 도착).

`MessageBacklog.AddAhead`: 깊이 > 1 에서 바로 다음 뷰의 prepare, commit 을 보관했다가 그 뷰가 시작하면 넘겨준다.
깊이 1 에는 보관소가 없고 동작은 upstream 그대로다(그런 노드는 sync 로 따라온다).

## 깊이 1 동일성

기준이 `baseline` 태그에서 upstream `fb0b9446` 으로 옮겨 간다. upstream 의 단위 테스트 전부와 새 통합 테스트 10개가 통과하고
`view_test.go` 는 upstream 과 같다.

메시지 히스토그램 테스트(`TestMessageHistogramMatchesBaseline`)의 기준 파일은 `baseline` 태그에서 기록한 것이라
둘째 시나리오에서 실패했다(prepare 48개, 기준 39개). 손대지 않은 upstream `fb0b9446` 에 같은 테스트 파일을 넣어 기록해 보니
upstream 도 48개다. 병합 오류가 아니라 upstream 이 바뀐 것이다. 기준 파일을 upstream `fb0b9446` 에서 다시 기록했다
(테스트만 따로 5회, 스위트 전체와 함께 2회, 범위를 합침).

## 게이트

기준 파일을 다시 기록한 트리에서 돌렸다(`4c8009aa` 는 그 트리에서 테스트 주석과, 검사에 쓰이지 않는 `runs`·`heart_beat` 최솟값만 다르다).

| 게이트 | 결과 |
|---|---|
| `go build ./...`, `go vet ./...` | 통과 |
| `golangci-lint run ./...` | 0 issues |
| mockery 재생성 뒤 diff | 없음 |
| `go test -count 1 -race ./...` (단위) | 통과 |
| `go test ./test -count=1` | **실패 1건** (229.5 s): `TestMessageHistogramMatchesBaseline/in_flight_then_view_change` 의 view-change 57개, 기준 54개 |
| `go test -race ./test -count=1` | 통과 (225.0 s), DATA RACE 0 |

view-change 는 타이머로 재전송되는 메시지다. 이 브랜치의 스위트 4회 중 3회는 54개, 1회는 57개였고, 손대지 않은 upstream 은
7회 모두 54개였다(`baseline` 태그에서 기록한 예전 기준은 54~57). 병합이 재전송을 한 번 더 만드는지, 타이밍 편차인지 가리지 못했다.
기준 파일은 기록한 그대로 두었다. 손으로 범위를 넓히지 않았다.

## 병합하지 않은 이유

통합 게이트가 4회 중 1회 실패했고(위), 아래가 정해지거나 확인되지 않았다. 이 PR 을 병합하면 `main` 의 깊이 1 이 더는 `baseline` 태그와 같지 않다.

1. **비교군이 바뀐다.** 지금까지의 모든 측정은 `baseline` = `32a628d6` 과의 비교다. 병합하려면 새 태그(`baseline-2` = `fb0b9446`)를 두고
   base 이미지를 다시 만들어 최소한 리더 크래시와 정상 셀을 다시 재야 한다. upstream 이 고친 것이 바로 뷰 체인지라
   "baseline 은 리더 크래시에서 복구하지 못한다" 는 결과가 달라질 수 있다.
2. **다음 뷰 투표 보관의 증거가 단위 테스트뿐이다.** 수정 뒤 통합 테스트는 8회 모두 통과했지만 그 8회에는 투표가 일찍 도착한
   경우가 없었다. 늦은 설치를 강제하는 통합 테스트가 필요하다.
3. **깊이 > 1 에서 carried 접두사의 둘째 제안부터는 메모리에만 있다.** 첫 제안만 upstream 의 기록 경로를 탄다. 뷰 체인지 도중
   재시작한 노드가 나머지를 잃었을 때의 동작(다른 노드에서 다시 받는지)을 테스트로 고정하지 않았다. 상태 전송 응답도 첫 제안만 알린다.
4. **두 쪽 테스트가 다른 것을 요구하는 곳은 깊이로 갈랐다.** 뷰 기록으로 끝나는 WAL 의 복원, 메타데이터 순번 검사,
   짝 없는 commit 의 처리, `StorePrepares` 의 다른 뷰 commit 거부. 깊이 1 은 upstream, 깊이 > 1 은 포크다. 설계 리뷰 대상이다.
5. 포크의 통합 테스트 6개가 기다리는 로그 줄이 바뀌었다(단언은 그대로).
6. **히스토그램 테스트의 view-change 57개**(위 게이트). 원인을 가린 뒤에야 깊이 1 이 upstream 과 같은 메시지를 보낸다고 말할 수 있다.
7. Fabric 은 `69c93043` 으로 측정했다. 병합하면 Fabric 포크의 의존성과 측정 이미지도 다시 만들어야 한다.
