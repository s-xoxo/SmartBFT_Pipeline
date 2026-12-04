# fix/adaptive-batch-guard — 대기 요청이 있으면 지연 가드가 물러선다

- PR: [s-xoxo/SmartBFT#15](https://github.com/s-xoxo/SmartBFT/pull/15), 병합 커밋 `adafcdb5` (2026-12-04)
- 브랜치: `fix/adaptive-batch-guard` (`main` 의 `e9bb140a` 에서 분기. 병합 시점의 `main` 은 `ffd0f2d3`(PR #14 포함)이고 겹치는 파일이 없어 rebase 하지 않았다. 합친 상태의 게이트는 PR #16 의 게이트다)
- 커밋 1개: `635fab60` `batch: let the latency guard yield to a backlog`
- 플래그: `Configuration.AdaptiveBatch` (기본 false)
- 발견 경위: Fabric 에서 W=4, MaxMessageCount 100, backlog 400 일 때 adaptive batch 가 정적 배치보다 느렸다
  (487.0, 531.3 대 685.3, 759.7 TPS). PR #13 뒤에도 같았고, 가드 G2 를 끈 대조 이미지는 678.8 TPS 였다
  ([2차 A5](../../results/2026-12-04-fabric-second/README.md)).

## 결함

G2: 라운드 지연의 빠른 EWMA 가 기준(최근 `RefWindow` 결정의 최솟값)의 `Gamma` 배를 넘으면 배치 크기를 ×0.75 로 줄이고
상한을 기억한다. 기준이 되는 가장 빠른 라운드는 **작은 배치의 라운드**다. 배치가 커지면 검증, 전송, 기록이 늘어 라운드가 길어진다.
그래서 부하가 이어지는 동안 가드는 배치가 자랄 때마다 그것을 지연 악화로 읽고 되돌렸다. Fabric 에서 블록당 9건에 묶였다.

길어진 라운드가 더 많이 싣는다면 악화가 아니다. 클라이언트가 보는 지연은 풀에서 기다린 시간 + 라운드이고,
대기 요청이 있을 때 배치를 줄이면 기다리는 시간이 늘어난다.

## 수정

G2 는 **풀에 기다리는 요청이 없을 때만**(`Waiting() == 0`) 걸린다. 대기 요청이 있으면 배치 크기는 전처럼 `CCap` 과
나이 가드 G1(가장 오래 기다린 요청의 나이, 즉 클라이언트가 실제로 보는 지연)이 묶는다.
대기 요청이 없는데 라운드가 느려진 경우(네트워크나 디스크가 느려짐)는 전과 같이 G2 가 걸린다.

## 깊이 1

튜너만 바뀌므로 `AdaptiveBatch` 가 꺼져 있으면 아무것도 달라지지 않는다. 켜져 있으면 깊이 1 에서도 같은 규칙이 적용된다
(대기 요청이 있을 때 G2 가 걸리지 않는다). 메시지 형식과 WAL 레코드는 바뀌지 않는다.

## 테스트

| 테스트 | 확인하는 것 |
|---|---|
| `TestTunerLatencyGuardYieldsToBacklog` | 대기 요청이 있는 동안 라운드가 기준의 `Gamma` 배를 넘어도 배치가 줄지 않고, 대기 요청이 없어지면 가드가 걸린다 |
| `TestTunerLatencyGuardShrinksAndRemembersCeiling` | 대기 요청 없이 느린 라운드: 전과 같이 줄이고 상한을 기억한다 |
| `TestTunerRecoversAfterPermanentLatencyStep` | 지연이 영구히 한 단계 오른 뒤: 대기 요청 없이는 가드가 걸렸다가 기준이 따라와 멈추고, 대기 요청이 생기면 상한까지 다시 자란다 |

## 게이트

`fix/adaptive-batch-guard` 에서 2026-12-04 실행.

| 게이트 | 결과 |
|---|---|
| `go build ./... && go vet ./...` | ok |
| `golangci-lint run ./...` | 0 issues |
| mockery 재생성 | drift 없음 |
| `go test -count 1 -race ./...` (internal, pkg, examples) | ok |
| `go test ./test/ -count=1` | ok 255.729s |
| `go test -race ./test/ -count=1` | ok 253.834s, DATA RACE 0 |

## Fabric 재측정

이미지 `fix`, RTT 20, MaxMessageCount 100, backlog 400, 40 s. [2차 측정 B2](../../results/2026-12-04-fabric-second/README.md).

| 셀 | W | 배치 | Caliper TPS | tx/block |
|---|---|---|---|---|
| fix-batch100-load400-w4-adaptive-1, -2 | 4 | adaptive | 702.1, 696.7 | 59.0, 64.5 |
| fix-batch100-load400-w4-static-1, -2 | 4 | 정적 | 713.4, 622.8 | 50.0, 50.1 |
| fix-batch100-load400-w1-adaptive | 1 | adaptive | 689.9 | 78.7 |
| fix-batch100-rate50-w4-adaptive (50 tx/s) | 4 | adaptive | 50.0 (평균 지연 0.07 s) | 3.5 |
| (수정 전) W=4 adaptive | 4 | adaptive | 531.3, 487.0 | 9.5, 9.0 |

adaptive batch 가 정적 배치와 같은 처리량을 낸다. 낮은 부하에서는 배치가 작게 유지된다.
양쪽 다 이 호스트의 상한(약 700 tx/s)에 닿으므로 "더 빠르다" 는 측정은 아니다.
