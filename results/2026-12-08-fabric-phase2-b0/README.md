# 2026-12-08 Fabric 7차 측정: Phase 2 B0 (합의 상태 머신 프로파일링)

Phase 1 이 병합된 코드에서 View 고루틴의 상태 머신(`run`, `processMsg`, `doPhase`, `stepWindow`)이 시간을 어디에 쓰는지 쟀다.
분석과 B1~B3 구현 계획은 [docs/notes/phase2-consensus-engine-optimization.md](../../docs/notes/phase2-consensus-engine-optimization.md) 에 있다.

- 하네스: `bench/fabric/build-p1.sh` (이미지), `bench/fabric/cell.sh` (셀, `TRACE=1`, 프로파일링 셀은 `PROFILE="1 2" PROFILE_RATES=1`),
  집계 `bench/fabric/trace.py <셀>`, 정족수 인지 지연의 분해 `bench/fabric/b1bound.py <셀>...` → [b1bound.jsonl](b1bound.jsonl)
- 이미지 `pipebft/orderer:p2base`: SmartBFT 로컬 브랜치 `diag/p2-base` `4268c366` (Phase 1 병합본 + 추적 + 상태 머신 계수기),
  Fabric 로컬 브랜치 `diag/p1-all` `b9f42d6168`. 병합 대상이 아니다. 추적 없는 빌드는 재지 않았다
- 구성: orderer 8 / 16 (정족수 6 / 11), Depth 4, 피어 1, RTT 50 ms, MaxMessageCount 10, backlog 400 의 닫힌 루프, 40 s
- 단일 호스트(Docker VM 10 vCPU), Caliper 는 같은 호스트에서 돈다

## 셀

| 셀 | 수 | 내용 |
|---|---:|---|
| `p2base-n{8,16}-w4-r{1,2}` | 4 | **측정 셀.** 추적만 켠다. 성능·지연·횟수는 이 셀의 값을 쓴다 |
| `p2base-n{8,16}-w4-prof` | 2 | **프로파일링 셀.** orderer 1(리더)·2 에서 CPU 20 s, mutex, block, goroutine 프로파일을 뜬다. 8노드에서 처리량이 25 % 낮다. TPS·지연 비교에 쓰지 않는다 |

- `cells/<셀>/`: `cell.json`(조건), `summary.json`(Caliper, 블록), `trace-summary.json`(단계별 지연, `state_machine`, `rx_wait`, 호스트 자원)
- `profiles/n{8,16}-orderer{1,2}-*.txt`: `cpu`(전체 상위), `cpu-view`(`View.run` 아래만), `mutex`, `block-view`(`View.run` 아래의 블로킹),
  `goroutines`(개수와 큰 묶음). `go tool pprof -top` 의 글 출력이다. 원본 `.pprof`, 추적 파일, 로그는 커밋하지 않았다

## 읽는 법과 한계

- `trace-summary.json` 의 `state_machine`: 블록당 이벤트·순회·슬롯 검사 횟수, 아무 것도 바꾸지 않은 순회의 비율과 시간, View
  고루틴이 일한 시간과 그 내역(`of_busy`). 리더와 팔로워(합계)를 따로 낸다
- `rx_wait`: 메시지가 수신 큐에서 기다린 시간. `while_view_busy` 는 그중 View 고루틴이 앞선 이벤트를 처리하던 부분이다
- `b1bound.jsonl`: 정족수 인지 지연을 바닥(그때 돌던 블로킹 단계의 나머지)과 초과(그 뒤)로 나눈 평균(ms). 초과분이 작업 순서로
  줄일 수 있는 상한이다
- 조건별 **2회**다. 반복 간 차이는 TPS 3~5 % 다
- 모든 값에 추적 부담이 들어 있다. `of_busy.rest_of_passes` 에는 계수기 자체의 비용도 들어 있다
- mutex·block 프로파일은 프로세스 시작부터의 누적이다(부하 구간만이 아니다). goroutine 은 한 시점이다
- 프로파일은 리더와 팔로워 하나씩, 한 번이다

## 요약

- blocks/s: 8노드 32.4, 33.6 / 16노드 17.6, 17.0 (유지율 52 %). 리더 제안→전달 p50 101 / 160~175 ms
- 메시지마다 Window 를 한 번 순회하고(순회당 3.5~4.0 슬롯) 그 43~53 % 는 아무 것도 바꾸지 않지만, 빈 순회는 1회 0.8~1.6 µs 다
- View 고루틴이 일하는 시간의 94~96 % 는 블로킹 단계 셋(제안 검증·WAL 저장, commit 서명·WAL 저장, Deliver)이고, 그 시간의
  93~96 % 는 CPU 를 쓰지 않는다. 블로킹 단계를 뺀 순회는 2.2~3.4 % (블록당 0.34~1.16 ms)
- 수신 큐 대기(평균 5~6 / 15~16 ms)의 99.9 % 는 View 고루틴이 앞선 일을 하는 동안이다
- 슬롯당 센 prepare 와 검증한 commit 은 Quorum−1 (5 / 10)이다. 이미 증분 집계다
- 정족수 인지 지연 중 작업 순서로 줄일 수 있는 상한: 리더 제안→전달의 3.2~3.9 % (8노드), 6.1 % (16노드)
