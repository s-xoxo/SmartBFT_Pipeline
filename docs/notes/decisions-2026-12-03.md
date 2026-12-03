# 10라운드 뒤 자율 진행에서 내린 선택 (2026-12-03)

10라운드 판정(`fix/follower-window` 승인, 발견 B upstream 보고 조건부 승인, adaptive-depth 목적은 재측정 뒤 결정)을
받은 뒤 "남은 작업을 선택해서 끝까지" 라는 지시로 진행했다. 리뷰어 확인 없이 내가 고른 것을 여기에 모은다.
각 항목은 되돌릴 수 있는 범위와 함께 적는다. **다음 리뷰에서 판정이 필요한 항목은 ★ 로 표시한다.**

## 선택 목록

| # | 사안 | 선택 | 근거 | 되돌리는 법 |
|---|---|---|---|---|
| 1 ★ | PR #9 병합 기준 "RTT 0 팔로워 sync 0" | 문자 그대로는 **미충족인 채 병합**. 수용 창 상한은 `4W` 유지 | RTT 0 의 sync 는 W=1(baseline 동작)에서 가장 많고 W 가 커질수록 줄어든다(3차 벤치: 809 → 82). 팔로워 탈락으로 리더가 멈추던 발견 A 는 사라졌다. `16W` 실험은 sync 수를 더 줄이지 못했다([fix-follower-window.md](../pr/fix-follower-window.md)) | 상한은 `acceptWindow()` 한 곳 |
| 2 | 하트비트 sync 임계값 일반화 | `fix/follower-window` 에 포함 | 수용 창을 넓히고 임계값을 그대로 두면 보관 중인 팔로워가 sync 로 빠진다. 같은 원인의 두 면 | PR #9 의 둘째 커밋 |
| 3 ★ | 발견 B upstream 보고 형식 | 새 이슈가 아니라 **기존 이슈 [#810](https://github.com/hyperledger/SmartBFT/issues/810) 의 코멘트** | #810 이 같은 현상(새 뷰 첫 제안 유실)을 다루고 있어 중복 이슈가 된다. 조건 4개(upstream `test/` 하네스로 baseline 만 재현, 현상 중심, 수정은 제안, #752 교차 참조)는 지켰다 | 코멘트 본문 사본: [upstream-810-comment.md](../../results/2026-12-03-view-start-race/upstream-810-comment.md) |
| 4 | upstream 동기화 시점 | feat 9 뒤로 미룸 | upstream main 46d5d10f 과의 차이가 feat 7·8 이 고치는 파일과 겹친다. 두 번 충돌을 풀지 않으려고 | `sync/` 브랜치 1개 |
| 5 ★ | 설정 배리어 신호 | proto 필드가 아니라 **선택적 콜백 `api.PipelineBarrier`** | WAL·메시지 형식 무변경, nil 이면 호출 없음(W=1 동일성 자동), Fabric 은 `IsConfigBlock` 한 줄 | [design-config-barrier.md](design-config-barrier.md) |
| 6 ★ | 직전 제안 전달 API | `Assembler`/`Verifier` 구현체가 **선택적으로 구현하는 확장 인터페이스**(`PipelineAssembler`, `PipelineVerifier`), 타입 단언으로 발견 | 기존 인터페이스와 mock 무변경, 구현하지 않은 앱은 지금과 같다 | [design-api-prev-proposal.md](design-api-prev-proposal.md) |
| 7 ★ | 배치 예약 결함 | feat 8 PR 의 **별도 커밋**으로 수정. 깊이 1 은 예약하지 않음, 깊이 2 이상은 조립된 제안의 요청만 예약 | PR #4 가 넣은 예약이 `NextBatch` 전체를 잡아 두는데, 조립기가 배치 일부만 쓰면(Fabric 은 설정 트랜잭션에서 자른다) 나머지가 다음 뷰까지 묶인다. **W=1 에서도 baseline 과 다른 동작**이었다 | 커밋 1개 |
| 8 | Fabric 의 `PipelineDepthMax` 전달 | 채널 설정이 아니라 **orderer.yaml 의 `Consensus` 맵**(노드 로컬) | 채널 설정에 넣으려면 fabric-protos 포크가 필요하다. 실험 단계에서는 로컬 옵션으로 충분하고 모든 노드가 같은 값을 써야 한다는 제약만 문서화 | fabric 포크 커밋 1개 |
| 9 ★ | adaptive-depth 의 목적 | **"처리량 무릎 탐색" 을 버리고 "팔로워 뒤처짐 완화" 로 축소** | 아래 절 | — |

## adaptive-depth 목적 판정 (3차 벤치 N=4/7/10)

10라운드 조건: "N² 메시지에서도 무릎이 보이지 않으면 팔로워 뒤처짐 완화로 축소".
결과는 [results/2026-12-03-third-bench](../../results/2026-12-03-third-bench/README.md).

| N | RTT 10 ms TPS, W=1 → 16 | 배율 | RTT 50 ms TPS, W=1 → 16 | 배율 |
|---|---|---|---|---|
| 4 | 2,433 → 36,585 | 15.0× | 613 → 9,492 | 15.5× |
| 7 | 2,550 → 36,510 | 14.3× | 607 → 9,279 | 15.3× |
| 10 | 2,283 → 36,149 | 15.8× | 556 → 8,800 | 15.8× |

- RTT 10 ms 이상에서는 N=10, W=16 까지 **TPS 가 W 에 선형**이고 뷰 체인지와 sync 가 0 이다. 무릎이 없다.
  이 영역에서 깊이를 줄일 이유가 없으므로 정적 W 가 최적이다.
- RTT 0(CPU 한계)에서는 W=4~8 에서 포화한다(N=10: 51k → 88k → 97k → 97k). 포화 뒤에도 TPS 가 떨어지지 않아
  "깊이를 줄여 얻는 처리량" 은 없다.
- 깊이가 영향을 주는 관측값은 **팔로워 뒤처짐(follower_lag)과 sync 수**뿐이다. RTT 0 에서만 나타난다.

따라서 feat 10 은 다음으로 좁힌다: 리더가 **커밋 정족수 밖 팔로워의 뒤처짐**을 보고 유효 깊이를 `[1, PipelineDepthMax]`
안에서 줄였다가 되돌린다. 처리량 목표 함수와 무릎 탐색(AIMD on TPS)은 넣지 않는다. 논문에서는 "적응형 깊이" 를
독립 기여가 아니라 파이프라이닝의 운영 안전장치로 서술한다.

## 3차 벤치가 확인한 것

- 발견 A 해소: RTT 0 TPS 가 W 에 따라 단조 증가(132k → 182k → 190k → 225k), 느린 팔로워 2대 셀도 같다.
- 발견 B: W=1 리더 크래시는 baseline·upstream·포크 **세 바이너리 모두** 9회 중 6회가 관측 35 s 안에 복구하지 못했고
  나머지 3회는 30.4~30.6 s 에 복구했다. 포크 W=4 는 3회 모두 2.6~2.9 s, 뷰 체인지 1회.
  Fabric 크래시 셀은 baseline 과 "W=1 + 재전송" 을 모두 잰다(10라운드 조건).
