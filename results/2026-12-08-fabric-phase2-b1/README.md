# 2026-12-08 Fabric 8차 측정: Phase 2 B1 (메시지 일괄 처리) 예비 측정

Phase 2 의 B1(View 고루틴이 블로킹 단계 사이에 대기 중인 이벤트를 꺼내는 변경)을 BASE(Phase 1 병합본)와 번갈아 쟀다.
설계, 테스트, 채택 판단은 [docs/notes/phase2-consensus-engine-optimization.md](../../docs/notes/phase2-consensus-engine-optimization.md) 에 있다.
**결론: TPS 와 제안→전달 지연이 BASE 의 반복 간 범위 안이라 B1 은 병합하지 않았다.**

- 하네스: `bench/fabric/cell.sh` (`TRACE=1`), 집계 `bench/fabric/trace.py <셀>`, 정족수 인지 지연의 분해
  `bench/fabric/b1bound.py <셀>...` → [b1bound.jsonl](b1bound.jsonl)
- 이미지: BASE = `pipebft/orderer:p2base` (B0 와 같다. SmartBFT 로컬 브랜치 `diag/p2-base` `4268c366`),
  OPT-B1 = `pipebft/orderer:p2b1` (SmartBFT 로컬 브랜치 `diag/p2-b1` `09a89bf1` = `diag/p2-base` + B1 커밋 `c4bd2fd9`).
  Fabric 은 둘 다 로컬 브랜치 `diag/p1-all` `b9f42d6168`. **둘 다 추적을 켠 빌드이고 병합 대상이 아니다.** 추적 없는 빌드는 재지 않았다
- 구성: orderer 16 / 8 (정족수 11 / 6), Depth 4, 피어 1, RTT 50 ms, MaxMessageCount 10, backlog 400 의 닫힌 루프, 40 s
- 순서: 반복 r1, r2 마다 16노드 BASE → 16노드 OPT-B1 → 8노드 BASE → 8노드 OPT-B1
- 단일 호스트(Docker VM 10 vCPU), Caliper 는 같은 호스트에서 돈다

## 셀

| 셀 | 수 | 내용 |
|---|---:|---|
| `p2base-n{16,8}-w4-r{1,2}` | 4 | BASE |
| `p2b1-n{16,8}-w4-r{1,2}` | 4 | OPT-B1 |

- `cells/<셀>/`: `cell.json`(조건), `summary.json`(Caliper, 블록), `trace-summary.json`(단계별 지연, `state_machine`, `rx_wait`, 호스트 자원)
- 추적 파일과 로그는 커밋하지 않았다. 프로파일링 셀은 없다

## 요약

| 셀 | blocks/s | Caliper TPS | 리더 제안→전달 p50 / p95 / 평균 (ms) | 블록당 순회(리더) | 수신 큐 대기 평균 / p95 (ms) |
|---|---:|---:|---|---:|---|
| 16노드 BASE r1 | 13.93 | 131.9 | 205 / 466 / 253 | 44.0 | 24.0 / 98 |
| 16노드 BASE r2 | 18.74 | 174.7 | 160 / 320 / 180 | 43.0 | 13.7 / 60 |
| 16노드 OPT-B1 r1 | 17.34 | 159.8 | 169 / 330 / 188 | 19.1 | 7.4 / 33 |
| 16노드 OPT-B1 r2 | 17.74 | 163.1 | 171 / 317 / 190 | 18.2 | 7.5 / 33 |
| 8노드 BASE r1 | 32.93 | 317.4 | 103 / 231 / 122 | 21.1 | 5.0 / 27 |
| 8노드 BASE r2 | 32.59 | 314.1 | 101 / 227 / 123 | 20.9 | 5.6 / 29 |
| 8노드 OPT-B1 r1 | 32.55 | 317.1 | 101 / 230 / 123 | 11.5 | 3.1 / 16 |
| 8노드 OPT-B1 r2 | 34.31 | 309.2 | 106 / 233 / 117 | 11.4 | 3.4 / 16 |

- B1 은 순회 횟수와 수신 큐 대기를 절반 가까이 줄였지만 blocks/s, TPS, 제안→전달 지연은 BASE 의 범위 안이다
  (B0 의 BASE 2회: 16노드 17.6, 17.0 / 8노드 32.4, 33.6 blocks/s)
- 모든 셀에서 orderer 들의 마지막 블록 번호가 같고 뷰 체인지는 0 이다

## 한계

- 조건별 **2회**다. 채택 측정(5회)과 장애 셀, 4노드, Depth 1 은 돌리지 않았다
- 16노드 BASE r1 은 fsync 평균이 12.6 ms 로 다른 16노드 셀(7.4~8.5 ms)보다 느렸다. 호스트 상태로 본다(추론)
- 16노드 OPT-B1 에서 실패 tx 1, 2건과 sync 가 있었다(r1 orderer 3대, r2 2대). BASE r1 에도 sync 가 있다. 2회로는 B1 의 영향인지 가릴 수 없다
- `p2b1-n8-w4-r2` 는 계측값 일부가 음수다(리더 prepare 인지 평균 −1.5 ms). 계측 오차로 보이며 원인은 확인하지 않았다
- 모든 값에 추적 부담이 들어 있다
