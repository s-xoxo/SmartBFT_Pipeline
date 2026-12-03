# 2026-12-03 체인 애플리케이션 대조 실험

- 대상: SmartBFT 포크 `feat/api-prev-proposal` (`b321cb2d`), 테스트 앱이 확장 인터페이스를 숨긴 상태 (`App.plainOnly = true`)
- 목적: 제안을 직전 제안에 연결하는 애플리케이션이 `api.PipelineAssembler` 와 `api.PipelineVerifier` 없이 깊이 1 초과로 돌면 무엇이 깨지는지 관측한다. 설계: [design-api-prev-proposal](../../docs/notes/design-api-prev-proposal.md)
- 구성: 4 노드 인메모리 클러스터. 테스트 앱 체인 모드(`App.chained`): 제안 헤더 = sha256(직전 제안 헤더 ‖ 페이로드), 검증기는 헤더가 직전 제안을 잇지 않으면 거부, 전달 시 체인이 끊기면 panic
- 실행: `TestPipelineChainedProposals/depth_4` 와 `TestPipelineChainedLeaderRestart`(깊이 3)에 `plainOnly` 만 켠 임시 변경(커밋하지 않음), 1 회

## 결과

두 가지 실패가 같은 실행에서 나왔다.

| 테스트 | 노드 | 사건 |
|---|---|---|
| ChainedProposals 깊이 4 | 1 (리더) | 순번 1~4 를 모두 제네시스 헤더(`e3b0c442…`)로 제안. 조립기가 "마지막으로 전달한 제안"에 연결했고 아무것도 전달되지 않았기 때문 |
| ChainedProposals 깊이 4 | 2 | 순번 1 을 전달하기 전에 검증한 순번 2, 3 은 **수락**. 순번 1 을 전달한 뒤 검증한 순번 4 는 "Received bad proposal: … does not follow the previous proposal" 로 **거부** |
| ChainedLeaderRestart 깊이 3 | 3 | 순번 1 을 전달하기 전에 순번 2 를 검증해 **수락**. 이후 순번 2 를 전달하다 체인 검사에서 panic ("Delivered a proposal … that does not follow the last one") |

같은 헤더의 제안을 검증 시점에 따라 거부하거나 수락한다. 판정이 "그 노드가 직전 순번을 이미 전달했는가"라는 타이밍에 달려 있다. 거부 쪽은 활성(liveness) 문제이고, 수락 쪽은 애플리케이션이 끊긴 체인을 전달하게 되는 문제다.

확장 인터페이스를 켠 같은 테스트는 깊이 1 과 4, 리더 재시작, 뷰 체인지에서 모두 통과한다(거부 0, 체인 연속).

## 파일

- [control-excerpt.log](control-excerpt.log): 제안, 거부, panic 줄
- `control-full.log.gz`: 전체 로그

## 한계

1 회 실행. 어느 노드가 거부하고 어느 노드가 수락하는지는 타이밍에 따라 달라진다.
