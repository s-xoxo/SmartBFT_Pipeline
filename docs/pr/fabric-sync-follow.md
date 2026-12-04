# fabric: Consensus.SyncFollow — sync 가 목표 높이를 지나 스트림을 이어 받는다

- 저장소: s-xoxo/fabric, 브랜치 `feat/smartbft-pipeline` (PR 없이 브랜치에 직접 커밋)
- 커밋: `c03c78c8b0` (localconfig 캐시), `0d50afdc8f` (SmartBFT 포크 `e40982c6` 로 이동), `bec08b207e` (SyncFollow)
- 플래그: `Consensus.SyncFollow` (orderer.yaml 의 로컬 옵션, 기본 false, 환경 변수 `ORDERER_CONSENSUS_SYNCFOLLOW`)

## 결함

BFT sync 는 시작할 때 목표 높이를 한 번 정한다. 클러스터가 계속 순서를 정하고 있으면 sync 가 그 높이에 닿았을 때 클러스터는
이미 그 뒤에 있다. 그 차이가 합의 라이브러리가 메시지를 보관하는 범위(W=4 에서 64 순번)보다 크면 노드는 다시 sync 로 가고,
연결을 새로 맺고, 같은 결과가 된다. 편도 100 ms 가 추가된 링크에서 sync 한 번이 약 4.7 s 인데 초당 50블록의 클러스터는
64 순번을 1.28 s 에 지난다. baseline 도 같다.

## 수정

옵션을 켜면, 목표 높이에 닿은 sync 가 이미 열려 있는 deliverer 스트림에서 블록을 계속 받아 커밋한다. 멈추는 조건은 둘이다.

- 100 ms 동안 다음 블록이 오지 않는다(스트림이 더 줄 것이 없다).
- 이어 받기를 시작한 뒤로, 그때까지 sync 에 걸린 시간만큼 지났다(부하가 걸린 클러스터는 블록을 멈추지 않으므로 상한이 필요하다).

이어 받는 블록은 앞의 블록과 같은 BFT deliverer 가 검증한다. "consensus" 복제 정책에만 적용된다.

코드: `BFTSynchronizer.followStream`, `SyncBuffer.PullBlockWithin`, `synchronizerCreator.followStream`,
`PipelineConfig.SyncFollow`.

## 같이 들어간 것

- `orderer/common/localconfig`: 첫 `Load` 가 읽은 그대로를, 그 뒤의 `Load` 는 캐시에서 되읽은 것을 돌려줘
  `PipelineDepthMax` 의 타입이 int 와 float64 로 달랐다. `TestLoadCached` 가 이 옵션이 생긴 뒤로 실패하고 있었다(이번에
  발견). 첫 `Load` 도 캐시 형태를 돌려주게 했다.
- SmartBFT 포크를 `e40982c6` (PR #18, #19, #20)으로 옮기고 vendor 를 다시 만들었다.

## 테스트

| 테스트 | 확인하는 것 |
|---|---|
| `TestSyncBuffer_PullBlockWithin` | 있는 블록은 바로 준다. 오지 않으면 시간 뒤에 nil. 멈추면 nil |
| `TestBFTSynchronizer/follows the stream past the target height` | 목표 높이 102 에서 b102 까지 받아 원장이 103 이 된다 |
| `go test -race ./orderer/consensus/smartbft/...` | ok |
| `go test ./orderer/common/localconfig/... ./orderer/common/server/...` | ok |

Fabric 의 통합 테스트(`integration/`)와 전체 단위 테스트는 돌리지 않았다.

## 측정

[results/2026-12-04-sync-follow](../../results/2026-12-04-sync-follow/README.md). 같은 이미지에서 옵션을 끄고 켜며 4회씩:
끈 쪽은 4회 중 3회 탈락(orderer4 가 합의로 받은 블록 0, 0, 11개), 켠 쪽은 4회 모두 합류(53~77 % 를 합의로 받음, sync 1~2회).
처리량은 낮아지지 않았다.

## 남은 것

- 한 구성에서 4회씩이다. 더 느린 링크나 더 높은 블록률에서는 재지 않았다.
- 기본값은 꺼짐이다. upstream Fabric 에 제안하지 않았다.
- sync 가 연결을 새로 맺는 비용(높이 조회 1.11 s + 재연결 0.67 s)은 그대로다.
