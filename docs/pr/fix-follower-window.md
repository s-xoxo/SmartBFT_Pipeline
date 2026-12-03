# fix/follower-window — 수용 창을 low 위 4W 까지 (PBFT 워터마크), 하트비트 임계값 일반화

- 브랜치: `fix/follower-window` (base `main` = `18fad70c`, PR #8 포함)
- 커밋: `view: keep messages up to four windows above the low watermark`
- 배경: 2차 벤치 발견 A. 프로세스 분리 + 실제 TCP 에서 W>1 팔로워가 리더보다 두 결정 이상 뒤처지면 리더의 새 pre-prepare 가 팔로워 수용 창 `[low, low+W]` 밖이라 버려지고, 팔로워는 sync 로만 회복하며 파도마다 반복한다. 팔로워 둘이 빠지면 리더가 정족수를 잃고 다음 재전송(6 s)이나 뷰 체인지까지 멈춘다(RTT 0 의 W=2/4/8 셀이 첫 1 s 뒤 영구 정지). 리뷰 10라운드 결정: PBFT 워터마크 방식.

## 무엇을

| | W=1 | W>1 |
|---|---|---|
| 수용 상한 `low + A` (`acceptDepth`) | A=1 → `{S, S+1}` (변경 없음) | A = `storedWindows × W` = 4W |
| 처리 구간 | `[low, low+1)` | `[low, low+W)` (변경 없음) |
| 하트비트 즉시 sync | `ourSeq + 1 < hb.Seq` (변경 없음) | `ourSeq + 4W < hb.Seq` |
| 하트비트 `followerBehind` | `ourSeq + 1 == hb.Seq` (변경 없음) | `ourSeq < hb.Seq ≤ ourSeq + 4W` |

- `internal/bft/util.go`: `storedWindows = 4`, `acceptDepth(depth)`.
- `internal/bft/view.go` `processMsg`: 상한을 `low + v.acceptDepth()` 로. `[low+W, low+A]` 의 메시지는 슬롯에 보관만 하고, WAL 저장과 prepare 송신은 슬롯이 처리 구간에 들어와 접두사 조건(D2)을 만족할 때 일어난다. 상한 초과는 지금처럼 버리고 `discoverIfSyncNeeded`.
- `internal/bft/heartbeatmonitor.go`: `HeartbeatMonitor.PipelineDepth`, `handleHeartBeat` 의 두 임계값을 같은 `acceptDepth` 로. 창만 넓히면 하트비트 규칙이 같은 팔로워를 sync 로 보내 효과가 없어 함께 넣음.
- `pkg/consensus/consensus.go`: `leaderMonitor.PipelineDepth = c.Config.EffectivePipelineDepth()`.

## 안전성

수용 범위는 "무엇을 기억하는가" 만 바꾼다. "언제 투표하는가"(D2 접두사 규칙, 슬롯당 pre-prepare 1개, 송신자당 1표), WAL 에 쓰는 범위(feat 5 의 `C+W` 복원 상한), 뷰 체인지 in-flight 접두사(feat 6)는 그대로다. 메모리는 `W + 4W + 1` 슬롯으로 유한하다.

## W=1 동일성

`acceptDepth(1) = 1` 이라 라우팅 조건과 하트비트 조건이 원문과 같은 식이 된다. `TestMessageHistogramMatchesBaseline`, `TestViewSlotRouting`(depth 1: `{low, low+1}` 수용, `low+2` 거부), `TestFollowerBehindPipelined`(depth 1: 리더 seq 10 → sync 0, 11 → sync 1) 통과.

## 테스트

- 단위: `TestViewSlotRouting`(경계 `low+4W` 수용, `low+4W+1` 거부), `TestViewKeepsPrePreparesAboveWindow`(창 위 pre-prepare 를 보관했다가 low 전진 시 prepare, 폐기 로그 0), `TestFollowerBehindPipelined`(depth 4, ourSeq 9: 리더 seq 11·25 → sync 0, 26 → sync 1).
- 통합: **`TestPipelineFollowerBehindKeepsUp`**. 인메모리 네트워크는 전역 FIFO 라 발견 A 가 재현되지 않으므로 `laggingHandler` 로 피어별 스트림 지연을 만든다(노드 4 가 팔로워 2·3 의 투표를 2W 순번 늦게 받음). W=4, 48 요청: 노드 4 는 sync 0, 폐기 로그 0 으로 전 순번을 같은 순서로 전달. **옛 창(`return depth`)으로 되돌리면 실패**(폐기 로그 발생, 노드 4 가 sync 로 따라옴). 10회 연속 통과.

## 게이트

```
go build ./... && go vet ./...                      ok
golangci-lint run ./...                              0 issues
mockery 재생성                                        drift 없음
go test -count 1 -race (internal, pkg)               ok
go test ./test/ -count=1                             ok 226.808s
go test -race ./test/ -count=1                       ok 232.638s (DATA RACE 0)
```

## 병합 기준 (리뷰 10라운드) — RTT 0, 15 s, K=1024, 프로세스 분리

| W | 수정 전 TPS (2차 벤치) | 수정 후 TPS | 수정 후 팔로워 sync | 느린 팔로워 2개(GOMAXPROCS 1) TPS / sync |
|---|---|---|---|---|
| 1 | 131,818 | 131,735 | 1,008 | 138,481 / 2,184 |
| 2 | 15,925 (1 s 뒤 영구 정지) | 182,988 | 365 | 178,771 / 789 |
| 4 | 6,916 (정지) | 200,430 | 81 | 201,894 / 203 |
| 8 | 4,743 (정지) | 213,408 | 56 | 219,930 / 66 |

- **리더 정지는 사라졌다.** W=2/4/8 모두 15 s 를 뷰 체인지 0, 프레임 드롭 0 으로 완주하고 RTT 0 에서도 TPS 가 W 와 함께 오른다(1.39×, 1.52×, 1.62×). 느린 팔로워 2개 셀도 같다.
- **"팔로워 sync 0" 은 RTT 0 에서 충족하지 못했다.** 남은 sync 는 전부 상한 경계에서 일어난다(sync 시점의 격차 중앙값이 정확히 4W+1: 9, 17, 33). closed-loop RTT 0 은 CPU 포화 구간이라 가장 느린 팔로워의 뒤처짐이 유한한 상한을 넘는 순간이 생기고, 그때는 PBFT 와 같이 상태 전송으로 넘어간다. baseline 인 W=1 도 같은 조건에서 1,008 회 sync 한다(격차 2). 상한을 16W 로 올린 실험 빌드에서도 123 / 2 / 24 회가 남아 상한 크기로는 0 이 되지 않는다. 4W 유지(메모리 상한이 배치 크기 × 슬롯 수이므로).
- RTT ≥ 50 의 sync 유무는 재측정 매트릭스(`results/2026-12-03-third-bench/`)에서 확인.

## 플래그

`PipelineDepthMax`. 1(기본)이면 변경 없음.

## 참고

설계 `docs/notes/design-pipeline-window.md` §19, 결정 `docs/notes/decisions-2026-11-04.md` 10라운드, 발견 A `results/2026-11-05-second-bench/README.md`.
