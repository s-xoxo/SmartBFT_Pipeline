# 2026-12-08 Fabric 6차 측정: Phase 1 (저수준 CPU 최적화) 전후 비교

Phase 1 의 네 변경(A1 로그 인자 지연 평가, A2 필요한 만큼만 커밋 서명 검증, A3 브로드캐스트 한 번 인코딩, A4-b 전송 고루틴
제거)을 빌드를 나눠 쟀다. 분석과 결론은 [docs/notes/phase1-core-optimization.md](../../docs/notes/phase1-core-optimization.md) 에 있다.

- 하네스: `bench/fabric/build-p1.sh` (이미지), `bench/fabric/matrix9.sh quick|crash|crash-again` (셀), 집계 `bench/fabric/trace.py <셀>`,
  비교표 `bench/fabric/phase1.py <결과 디렉터리>` → [phase1.md](phase1.md), [phase1.json](phase1.json)
- 이미지 6종 `pipebft/orderer:p1{base,a1,a2,a3,a4,all}`: 기준(SmartBFT `e40982c6`, Fabric `bec08b207e`)과 그 위에 항목 하나씩,
  전부. 모두 추적 이벤트를 더한 로컬 전용 브랜치 `diag/p1-*` 에서 만들었다(병합 대상이 아니다). 추적 없는 빌드는 재지 않았다
- 구성: orderer 4 / 8 / 16 (정족수 3 / 6 / 11), 피어 1, RTT 50 ms, MaxMessageCount 10, backlog 400 의 닫힌 루프, 40 s
- 단일 호스트(Docker VM 10 vCPU), Caliper 는 같은 호스트에서 돈다. 16노드의 수치는 이 호스트의 CPU 한계에 묶여 있다

## 셀

| 셀 | 수 | 내용 |
|---|---:|---|
| `p1{base,all}-n{4,8,16}-w{1,4}-r{1,2}` | 24 | 기준과 전체 적용, 여섯 조건, **2회씩** |
| `p1{a1,a2,a3,a4}-n16-w4-r{1,2}` | 8 | 항목별 빌드, 16노드 W=4 에서만, 2회씩 |
| `p1{base,all}-follower-crash`, `-r2`~`-r4` | 8 | 4노드 W=4, 부하 60 s, 30 s 에 orderer4 를 죽이고 10 s 뒤 다시 띄움 |
| `p1{base,all}-leader-crash` | 2 | 4노드 W=4, 30 s 에 리더를 죽임 |

셀마다 `cell.json`(조건), `summary.json`(Caliper, 블록, 공백, 뷰 체인지, sync), 추적 셀은 `trace-summary.json`(단계별 지연, 검증·인코딩
횟수, 런타임 표본)과 `cpu.json`(cgroup CPU)이 있다. 원본 로그와 추적 파일은 커밋하지 않았다.

## 읽는 법과 한계

- [phase1.md](phase1.md) 의 값은 **2회의 평균 (낮은 값–높은 값)** 이다. 표 제목의 "medians" 는 2회에서는 평균과 같다. `clear` 는 기준과
  범위가 겹치지 않는다는 뜻이고, 2회로는 겹치지 않아도 우연일 수 있다
- 지정된 측정 조건은 "동일 조건 최소 5회" 였다. 측정 시간을 1시간 안으로 줄이면서 2회로 했고, 항목별 빌드는 한 조건에서만 쟀다
- 16노드 W=4 는 회마다 두 상태로 갈린다(예: 기준 12.3, 15.3 blocks/s). 이 조건의 TPS·지연·CPU 차이는 판단에 쓸 수 없다

## 요약

- TPS, blocks/s: 어느 조건에서도 기준과 전체 적용의 범위가 겹친다
- 블록당 orderer CPU: 8노드 W=1 에서만 범위를 벗어나 줄었다 (132.9 → 127.3 ms, −4.2 %)
- 슬롯·노드당 커밋 서명 검증: 2.5 / 6.0 / 12.4 → 2 / 5 / 10 (Quorum−1)
- 메시지당 인코딩: 1 → 0.38 / 0.19 / 0.11~0.14 (4 / 8 / 16노드)
- 블록당 할당 객체: −4.5 % / −10~12 % / −18~21 %. 블록당 고루틴 깨우기: −10~−21 %
- 16노드 W=1 에서 커밋 정족수 "도착 → 검증·집계" p50 이 0.70 → 1.13 ms (리더) 로 늘었다. 제안→전달 p50 은 구분되지 않는다
- 장애 셀 10개: Caliper 실패 0, 살아 있는 orderer 의 마지막 블록 일치. 팔로워 크래시 뒤 약 11.5 s 정지가 기준 4회 중 2회, 전체 적용
  4회 중 3회. 전체 적용 1회(`p1all-follower-crash`)에서 orderer2 가 sync 를 16회 부르고 뷰 체인지가 한 번 있었다(보고서 7.2절)
