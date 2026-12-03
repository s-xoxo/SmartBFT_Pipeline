# 2026-12-03 설정 배리어 대조 실험

- 대상: SmartBFT 포크 `feat/config-barrier` 작업 트리 (main `761e7d46` 기준), 테스트 앱의 `IsBarrier` 만 끈 상태 (`App.noBarrier = true`)
- 목적: 배리어 없이 W>1 에서 reconfig 를 파이프라인에 태우면 무엇이 깨지는지 한 번 관측해 둔다. 설계: [design-config-barrier](../../docs/notes/design-config-barrier.md)
- 구성: 4 노드 인메모리 클러스터, W=3, 요청 6 건. 3 번째 요청이 검증 시퀀스를 올리는 reconfig (`Reconfig.InLatestDecision`)
- 실행: `TestReconfigFlushesPipeline` 과 같은 시나리오에서 커밋 보류만 뺀 임시 테스트 (`TestZZControlNoBarrier`, 커밋하지 않음), 1 회

## 결과

| 시각 | 노드 | 사건 |
|---|---|---|
| 20:45:56.009 | 1 (리더) | 시퀀스 1, 2, 3 제안. 3 이 reconfig |
| 20:45:56.066 – .097 | 1 | reconfig 전달 전에 시퀀스 4, 5 제안 (검증 시퀀스 0) |
| 20:45:56.111 | 1 | reconfig 완료, 컴포넌트 재생성. "Starting view with number 0, sequence 4" |
| 20:45:56.114 – .117 | 1 | 재생성된 컨트롤러가 시퀀스 4, 5, 6 을 다른 내용으로 다시 제안 |
| 20:45:56.139 이후 | 2, 3, 4 | "Got wrong digest at processPrepares / processCommits" (시퀀스 4, 5) 반복 |
| 20:46:56 | 1 | 60 초 안에 6 건 중 3 건만 전달. 테스트 실패 |

같은 시퀀스 4, 5 에 서로 다른 두 제안이 존재했다. 팔로워마다 옛 제안을 받은 시점과 재생성 시점의 순서가 달라 정족수가 한쪽으로 모이지 않았다.

배리어를 켠 같은 시나리오 (`TestReconfigFlushesPipeline`) 는 6 건 전부 전달, 거부 0, 뷰 체인지 0 이다.

## 파일

- [control-nobarrier-excerpt.log](control-nobarrier-excerpt.log): 제안, reconfig, wrong digest, 실패 줄만 추린 것
- `control-nobarrier-info.log.gz`: DEBUG 를 뺀 전체 로그

## 한계

1 회 실행. 실패 양상 (어느 시퀀스에서 멈추는지) 은 타이밍에 따라 달라질 수 있다. 여기서 주장하는 것은 "배리어 없이는 깨질 수 있다"까지다.
