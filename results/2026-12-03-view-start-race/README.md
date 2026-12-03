# 2026-12-03 발견 B: 새 뷰 시작 전에 도착한 메시지 유실 (원본 재현과 upstream 보고)

- 대상: upstream main `46d5d10f`, 기준선 `32a628d6` (둘 다 포크 변경 없음)
- 보고: hyperledger/SmartBFT#810 에 댓글로 추가 (https://github.com/hyperledger/SmartBFT/issues/810#issuecomment-7377295677). 같은 현상을 다루는 이슈가 메인테이너 이름으로 이미 열려 있어 새 이슈 대신 세 번째 진입 경로와 재현 테스트를 붙였다.
- 논문 위치: #752 와 함께 "연구 과정에서 발견, 보고한 원본 결함". B 는 부수 결과.

## 현상

뷰 체인저가 새 뷰 레코드를 WAL 에 쓰는 동안 컨트롤러는 아직 옛 뷰에 있다. 그 사이 도착한 새 뷰의 pre-prepare 와 prepare 는 정지된 옛 뷰로 전달되어 버려진다. 리더는 다시 보내지 않는다. 늦은 노드의 표가 정족수에 필요하면 새 뷰는 멈추고 추가 뷰 체인지로만 풀린다.

## 재현 (원본 `test/` 하네스, 포크 코드 없음)

[new_view_first_proposal_test.go.txt](new_view_first_proposal_test.go.txt) 를 `test/` 에 넣고 `go test ./test/ -run TestFirstProposalOfNewViewReachesSlowFollower -count=1`.

4 노드, 뷰 0 리더 (노드 1) 단절, 노드 4 의 `WAL.Append` 에 200 ms 지연. 남은 3 노드가 정확히 정족수라 뷰 1 리더 (노드 2) 는 두 팔로워의 표가 모두 필요하다.

| 커밋 | 결과 | 제출부터 전달까지 | 노드 2 가 시작한 뷰 |
|---|---|---|---|
| upstream main `46d5d10f` | FAIL | 9.40 s | 1, 2, 3 |
| 기준선 `32a628d6` | FAIL | 9.22 s | 1, 2, 3 |

노드 4 타임라인 (upstream main, [node4-view1-window.log](node4-view1-window.log)):

| 시각 | 사건 |
|---|---|
| 16.867 | 뷰 1 의 NewView 수신, 새 뷰 레코드 기록 시작 |
| 16.888 | 리더의 PrePrepare (뷰 1, 시퀀스 1) 와 노드 2 의 prepare 수신 |
| 16.893 | 노드 3 의 prepare 수신 |
| 17.073 | WAL 기록 완료 |
| 17.074 | "ViewChanged, the new view is 1", "Starting view with number 1" |

세 메시지는 뷰 1 시작 190 ms 전에 도착해 버려졌다.

## 프로세스 분리 벤치의 관측 (리더 크래시, RTT 50 ms, W=1)

[3차 벤치](../2026-12-03-third-bench/README.md) 크래시 셀. 벤치 로그는 WARN 수준이라 유실된 메시지 자체는 보이지 않는다. 같은 원인이라는 것은 추정이다.

## 포크에서의 상태

- W>1: PR #8 의 pre-prepare 재전송이 첫 제안을 다시 보내 복구한다 (3차 벤치 W=4: 3 회 전부 뷰 체인지 1 회, 복구 2.6–2.9 s).
- W=1: 기준선과 바이트 동일을 유지하므로 재전송이 없고 결함이 그대로 남는다. Fabric 크래시 셀은 기준선과 "W=1 + 재전송" 을 둘 다 측정한다 (검토 10 차 결정).

## 파일

- [upstream-810-comment.md](upstream-810-comment.md): 올린 댓글 원문
- `repro-upstream-46d5d10f.log.gz`, `repro-baseline-32a628d6.log.gz`: 재현 실행 전체 로그
