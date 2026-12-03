# 2026-12-03 요청 예약 대조 실험

- 대상: SmartBFT 포크 `feat/api-prev-proposal` 작업 트리, 예약 수정(`controller: reserve only the requests of the proposal`)을 뺀 상태
- 목적: 조립기가 받은 배치의 일부만 제안에 넣을 때 리더가 배치 전체를 예약하면 무엇이 일어나는지 관측한다
- 구성: 4 노드 인메모리 클러스터, 깊이 1 과 2, `RequestBatchMaxCount = 3`. 테스트 앱의 조립기는 `solo` 클라이언트의 요청을 혼자 제안에 넣는다(Fabric 이 config 트랜잭션을 블록 하나에 혼자 넣는 것과 같은 모양)
- 실행: `TestAssemblerCutsBatch`, 요청 a, solo, b 를 차례로 제출. 1 회

## 결과

| 깊이 | 전달 | 결과 |
|---|---|---|
| 1 | 3 건 중 1 건 | 60 초 시간 초과, 실패 |
| 2 | 3 건 중 1 건 | 60 초 시간 초과, 실패 |

리더는 배치 (a, solo, b) 를 받아 조립 전에 세 요청을 모두 예약했고, 조립기는 (a) 만 제안에 넣었다. a 가 전달되면 a 의 예약만 풀린다. solo 와 b 는 예약된 채 남아 다시 배치되지 않는다. 리더는 자기 자신을 고발하지 않고, 팔로워는 이 요청들을 갖고 있지 않으므로 뷰 체인지로도 풀리지 않는다.

깊이 1 에서도 같다. 이 예약은 feat 4(`feat/pipeline-window`)가 넣었고 깊이와 무관하게 실행됐다. 기존 테스트 앱의 조립기는 배치를 자르지 않아 드러나지 않았다.

## 수정

조립 뒤에 예약한다. 제안에 실제로 들어간 요청(`Verifier.RequestsFromProposal`)만, 깊이가 1 보다 클 때만. 깊이 1 은 다음 배치를 전달 뒤에 만들므로 예약이 필요 없고 baseline 과 같아진다. 수정 뒤 같은 테스트는 두 깊이 모두 (a), (solo), (b) 를 순서대로 전달하고 뷰 체인지가 없다.

## 파일

- [control-excerpt.log](control-excerpt.log): 실패 줄
- `control-full.log.gz`: 전체 로그

## 한계

1 회 실행. 인메모리 네트워크.
