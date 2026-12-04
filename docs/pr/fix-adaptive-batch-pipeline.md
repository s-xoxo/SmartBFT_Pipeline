# fix/adaptive-batch-pipeline — 진행 중인 제안이 여럿일 때 결정을 자기 제안과 맞춘다

- PR: [s-xoxo/SmartBFT#13](https://github.com/s-xoxo/SmartBFT/pull/13), 병합 커밋 `e9bb140a` (2026-12-04)
- 브랜치: `fix/adaptive-batch-pipeline` (base `main` = `3985d775`, PR #12 포함)
- 커밋 1개: `b19fac64` `batch: match decisions to their proposals when several are in flight`
- 플래그: `Configuration.AdaptiveBatch` (기본 false). 바뀌는 동작은 `PipelineDepthMax > 1` 에서만 보인다.
- 발견 경위: Fabric 측정(`results/2026-12-03-fabric-first/`)에서 W=4, MaxMessageCount 100, backlog 400 일 때 adaptive batch 가 정적 배치보다 느렸다(480.9 TPS, 블록당 8.7 tx 대 685.3 TPS, 블록당 46.6 tx). W=1 에서는 adaptive 가 조금 앞섰다(661.9 대 624.9 TPS). 원인을 찾다가 이 결함을 코드에서 발견했다.
- **병합 뒤 결과: 이 수정은 Fabric 의 그 느려짐을 없애지 못했다.** 결함은 실재하고 단위 테스트가 가르지만, Fabric 에서 배치를 작게 묶어 두는 주된 원인은 지연 가드 G2 의 제어 법칙이었다. 아래 "Fabric 재측정" 참고.

## 결함

`BatchTuner` 는 표본을 하나만 들고 있었다(`pending`): 리더가 마지막으로 제안한 배치. 깊이가 1 이면 다음 결정은 항상 그 배치의 결정이다. 깊이가 W>1 이면 결정은 그보다 W−1 개 앞선 제안의 것인데, 그 사이의 `OnBatch` 가 표본을 덮어썼다. 그래서

1. 지연 표본이 "가장 최근 제안부터 이 결정까지" 가 되었다. 실제 제안–결정 지연이 아니라 결정 간격에 가깝다.
2. 결정은 몰려서 난다. 몰린 결정 사이의 아주 짧은 간격이 `RefWindow` 최솟값(지연 기준)이 되었다.
3. 평소 간격이 그 기준의 `Gamma`(2.0)배를 넘으면 지연 가드 G2 가 거듭 걸려 배치 크기를 ×0.75 로 계속 낮춘다(단위 테스트로 재현한 경로. Fabric 에서 실제로 지배적이었던 경로는 아니다).
4. 배치의 크기와 채움(가득 참, 타임아웃)도 다른 제안의 결정에 붙었다.

## 수정

| | 전 | 후 |
|---|---|---|
| 표본 | `pending` 1개 | 제안 순번을 키로 하는 FIFO `inFlight` |
| 제안 시 | `OnBatch(batch, params)`, `NextBatch` 직후 | `OnBatch(seq, batch, params)`, 제안을 조립한 뒤(`proposalSequenceOf(proposal)`) |
| 결정 시 | `OnDecision()` | `OnDecision(seq)`, 그 순번의 표본을 꺼낸다 |
| 버리는 표본 | 없음 | 새 제안 순번 이상(교체된 제안), 결정 순번 미만(결정되지 않은 제안) |
| 풀 신호 | `Size()`, `OldestAge()` | `Waiting()`, `OldestWaitingAge()`: 진행 중인 제안이 예약한 요청은 뺀다 |

**파라미터 세대.** 파라미터를 바꾼 뒤에도 그 전에 만든 제안이 W−1 개까지 진행 중이다. 그 배치들은 바뀌기 전 파라미터의 결과이므로, 그대로 증거로 쓰면 지연이 한 번 튄 것으로 가드가 진행 중인 제안 수만큼 거듭 걸린다. `apply` 가 값을 실제로 바꿀 때마다 세대(`gen`)를 올리고, 표본은 만들어진 세대를 기억한다. 이전 세대의 배치는

- 지연 추정(EWMA, 기준 창)과 G1(드레인)에는 쓰인다. G1 은 지금의 풀을 보는 규칙이라 배치가 언제 만들어졌는지와 무관하다.
- G2 와 R1–R3(성장, 타임아웃)의 증거로는 쓰이지 않는다.

**풀 신호.** 예약된 요청은 이미 제안에 실려 가는 중이다. 다음 배치가 비워야 할 적체가 아니므로 backlog 와 가장 오래된 요청의 나이에서 뺀다. 깊이 1 에서는 예약이 없어 값이 같다.

## 깊이 1 동일성

깊이 1 에서는 표본이 항상 하나이고, 그 표본은 항상 현재 세대이며(파라미터는 결정 처리 중에만 바뀌고 그때 진행 중인 제안이 없다), 예약된 요청이 없다. 기존 튜너 테스트는 순번 인자만 더해 그대로 통과한다. 메시지 형식과 WAL 레코드는 바뀌지 않는다. 플래그가 꺼져 있으면 튜너 자체가 없다.

## 테스트

| 테스트 | 확인하는 것 |
|---|---|
| `TestTunerMatchesDecisionToItsProposal` | 10 ms 마다 제안하고 제안 100 ms 뒤에 결정되어 10개가 진행 중일 때, 결정마다 지연이 100 ms 로 재지고 G2 가 한 번도 걸리지 않는다. 옛 방식이면 지연이 10 ms 로 재진다 |
| `TestTunerDropsSamplesOfUndecidedProposals` | 튜너가 제안한 적 없는 순번의 결정은 무시한다. 결정되지 않고 건너뛴 순번의 표본은 버린다. 같은 순번을 다시 제안하면 옛 표본을 버리고 새 제안의 지연을 쓴다 |
| `TestTunerActsOnceOnBatchesBuiltBeforeAChange` | 깊이 4 에서 지연이 한 번 튀면 C 가 10 → 7 로 한 번만 내려간다. 바뀌기 전에 만든 3개의 결정으로는 다시 내려가지 않고, 새 파라미터로 만든 배치가 여전히 느릴 때 5 로 내려간다 |
| `TestReqPoolSizeGetters` | `Waiting`, `OldestWaitingAge` 가 예약된 요청을 빼고, 예약을 풀면 돌아온다 |
| `TestAdaptiveBatchGrowsUnderLoadPipelined` (통합) | 깊이 4 클러스터: 첫 배치 ≤ CInit, 부하에서 성장, 상한 이하, 네 노드가 같은 요청을 한 번씩 같은 순서로 전달, 한가해지면 CInit 로 복귀 |

통합 테스트는 인메모리 네트워크라 결정이 몰리는 양상이 재현되지 않는다. 결함을 가르는 것은 단위 테스트다. 종단 측정(아래 Fabric 재측정)에서는 이 수정의 효과가 보이지 않았다.

## 게이트

`fix/adaptive-batch-pipeline` 에서 2026-12-04 실행.

| 게이트 | 결과 |
|---|---|
| `go build ./... && go vet ./...` | ok |
| `golangci-lint run ./...` | 0 issues |
| mockery 재생성 | drift 없음 |
| `go test -count 1 -race ./...` (internal, pkg, examples) | ok |
| `go test ./test/ -count=1` | ok 250.381s |
| `go test -race ./test/ -count=1` | ok 241.824s, DATA RACE 0 |

전체 게이트 뒤에 lint(unparam) 지적 1건 때문에 새 통합 테스트의 클라이언트 수 상수만 바꿨다(3×200 → 4×150). 그 뒤 lint 0 issues, `go test ./test/ -run TestAdaptiveBatch -race -count=3` ok 를 다시 확인했다. 통합 스위트 전체는 다시 돌리지 않았다.

## Fabric 재측정 (2026-12-04, 병합 뒤 추가)

Fabric 포크 `710084e762`(SmartBFT `e9bb140a`)로 같은 셀을 다시 쟀다. W=4, MaxMessageCount 100, RTT 20 ms, 40 s.

| 셀 | adaptive batch | 부하 | Caliper TPS | blocks/s | tx/block |
|---|---|---|---|---|---|
| batch100-load400-w4 | off | 백로그 400 | 685.3 | 15.32 | 46.6 |
| batch100-load400-w4-2 | off | 백로그 400 | 759.7 | 15.77 | 49.4 |
| batch100-load400-w4-adaptive (수정 전) | on | 백로그 400 | 480.9 | 55.81 | 8.7 |
| batch100-load400-w4-adaptive-fix | on | 백로그 400 | 531.3 | 55.09 | 9.5 |
| batch100-load400-w4-adaptive-fix-2 | on | 백로그 400 | 487.0 | 54.91 | 9.0 |
| batch100-rate50-w4 | off | 50 tx/s | 50.0 | 12.83 | 3.9 |
| batch100-rate50-w4-adaptive (수정 전) | on | 50 tx/s | 50.0 | 13.72 | 3.6 |
| batch100-rate50-w4-adaptive-fix | on | 50 tx/s | 50.0 | 13.65 | 3.7 |

**수정 전후가 같다.** 백로그 부하에서 adaptive 는 여전히 블록당 9 tx 안팎이고 정적 배치보다 느리다(487.0–531.3 대 685.3–759.7 TPS). 고정 속도 50 tx/s 에서는 세 셀 모두 50.0 TPS 다.

### 진단 셀

튜너의 파라미터 변경 로그는 Debug 수준이고 측정은 INFO 로 돌기 때문에, 그 줄을 Info 로 올리고 `lFast`, `lRef`, 대기 요청 수를 덧붙인 일회용 이미지(`diag`)로 같은 셀을 한 번 더 돌렸다. 결과 489.5 TPS, 49.3 blocks/s, 블록당 9.87 tx. 리더(orderer1)의 변경 272건 전체는 `results/2026-12-03-fabric-first/diag/tuner-orderer1.txt`.

| 이유 | 건수 |
|---|---|
| FULL (R1, C ×1.25) | 131 |
| GUARD_DOWN (G2, C ×0.75) | 125 |
| RELAX | 9 |
| DRAIN (G1) | 3 |
| RESET | 2 |
| TIMEOUT_HIGH_FILL, TIMEOUT_LOW_FILL | 각 1 |

경과:

1. 처음 약 8 s 동안 FULL 이 C 를 25 → 99 로 올린다. G2 는 결정이 100개 쌓일 때까지 꺼져 있다. 그동안 `lFast` 는 0.13–0.19 s, `lRef` 는 부하가 붙기 전 첫 라운드들의 0.0393 s 그대로다.
2. 시작 10.5 s 뒤 G2 가 켜지자마자 걸린다: 99 → 74 → 55 → 41 → … → 2–9 (3 s 사이).
3. 이후 진동한다. C 가 3–9 이면 `lFast` 가 0.04–0.06 s(`lRef` 0.036–0.046 s 근처)로 내려와 FULL 이 C 를 몇 단계 올리고, 그러면 `lFast` 가 0.08–0.26 s 로 뛰어 GUARD_DOWN 이 다시 내린다. G2 가 걸릴 때 `lFast/lRef` 의 중앙값은 2.7 이다.
4. 그동안 풀에는 요청이 쌓여 있다. G2 가 걸린 125번 중 74 % 에서 대기 요청이 100개 이상이었다(중앙값 208).
5. DRAIN 이 세 번 C 를 100 으로 올렸지만 매번 G2 가 2 s 안에 한 자릿수로 되돌렸다.
6. 첫 G2 이후 C 의 시간 가중 중앙값은 9, 평균은 15.9 다.

```
04:24:02.963 max count 99, timeout 62.5ms (FULL) lFast 0.1372 lRef 0.0393 waiting 31
04:24:05.505 max count 74, timeout 62.5ms (GUARD_DOWN) lFast 0.0831 lRef 0.0393 waiting 0
04:24:08.755 max count 8, timeout 62.5ms (GUARD_DOWN) lFast 0.1546 lRef 0.0459 waiting 201
04:24:09.987 max count 2, timeout 62.5ms (GUARD_DOWN) lFast 0.1075 lRef 0.0382 waiting 350
04:24:10.604 max count 15, timeout 62.5ms (FULL) lFast 0.0400 lRef 0.0367 waiting 153
04:24:20.722 max count 100, timeout 12.5ms (DRAIN) lFast 0.3347 lRef 0.0363 waiting 329
04:24:22.678 max count 4, timeout 12.5ms (GUARD_DOWN) lFast 0.0834 lRef 0.0363 waiting 220
```

### 해석

Fabric 에서 C 를 바닥에 묶는 것은 표본 대응이 아니라 **G2 의 제어 법칙**이다. G2 는 "라운드 지연이 최근 최솟값의 2배를 넘으면 배치가 라운드를 무겁게 만든다" 고 본다. 이 환경(단일 호스트, CPU 가 병목, 파이프라인 깊이 4, 닫힌 고리 백로그)에서는 큰 배치의 라운드 지연이 작은 배치의 2–5배가 되는 것이 정상 상태다. 그래서 가드는 처리량이 더 높은 운전점을 과부하로 판정하고, 요청 수백 개가 기다리는 동안 배치를 바닥 근처로 내린다. 기준이 "작고 가벼운 배치에서 본 최솟값" 이라는 점과 백로그를 보지 않는다는 점이 겹친 결과다.

W=1 에서 adaptive 가 뒤지지 않은 것(661.9 대 624.9 TPS)과는 모순되지 않는다. W=1 은 라운드가 겹치지 않아 지연이 배치 크기에 덜 민감하다. 다만 W=1 셀에는 튜너 로그가 없어 G2 가 얼마나 걸렸는지는 확인하지 않았다.

### 하지 않은 것

시간 상자를 "수정 1회, 재측정 1회, 그래도 정적 배치에 뒤지면 그대로 보고" 로 잡았으므로 두 번째 수정은 하지 않았다. 후속 후보:

- `lRef` 를 작은 배치의 지연에서 뽑지 않는다(배치 크기로 정규화하거나 현재 C 대역의 표본만 쓴다).
- 대기 요청이 늘고 있으면 G2 를 걸지 않는다.
- 깊이 2 이상에서는 G2 를 기본으로 끄고 G1 과 R1 만 쓴다.

어느 것이든 설계 문서의 안정성 논증(S4)을 다시 해야 한다. `AdaptiveBatch` 의 기본값은 false 그대로이고, **깊이 2 이상에서 부하가 포화이면 켜지 않는 것이 맞다**는 것이 현재 결론이다.

## 남긴 것

- 위의 G2 제어 법칙 문제. 이 PR 의 범위가 아니다.
- G2 는 결정이 `RefWindow` 개 쌓이면 켜지는데, 그때 창 안에 첫(가속 중) 표본이 남아 있다. 첫 지연이 정상 상태의 절반 미만이면 한 번 걸릴 수 있다. 깊이 1 에서도 같은 성질이라 이 PR 에서 바꾸지 않았다. 진단 셀에서 실제로 이 순간에 첫 GUARD_DOWN 이 났다.
- 튜너 파라미터(Gamma, RefWindow, K 등)는 바꾸지 않았다.
