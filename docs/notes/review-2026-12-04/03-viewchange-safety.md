# 03. View change 안전성 — 다중 in-flight (feat 6), 질문 13–20

심사 일자: 2026-12-04. 관점: 저널 심사위원(회의적 독자).

- 기준 코드: `SmartBFT` main `69c93043` (Merge PR #16). 베이스라인은 태그 `baseline` = `32a628d6` (#742).
- 방법: **코드와 문서 읽기만** 했다. `go build`, `go test`, 린터, 벤치마크는 실행하지 않았다(측정 진행 중). 따라서 아래의 반례 후보는 전부 "코드 경로를 따라가서 얻은 스케줄"이고 실행으로 재현한 것이 아니다.
- 표기: "증명됨"은 문서에 단계가 다 적혀 있고 각 단계가 코드와 일치할 때만 쓴다. "테스트 통과"는 증명이 아니며 따로 적는다. 확인하지 못한 것은 **미확인**이라고 적는다.
- `wt-sync-upstream/` (브랜치 `sync/upstream-fb0b9446`, HEAD `4c8009aa`) 는 **main 에 병합되지 않았다.** 이 브랜치 이야기는 매번 "미병합"이라고 표시한다.
- 링크는 `/Users/liam/Desktop/smartbft` 기준 상대 경로다.

## 요약 판정

1. 문서의 Lemma 1–5 는 **증명이 아니다.** 한두 줄짜리 주장이거나 증명 스케치이고, Lemma 1 과 Lemma 5 는 적힌 문장 그대로는 코드에서 **거짓**이다(각각 §15 참조).
2. 안전성 논증 전체가 기대는 전제 — "commit 서명을 보낸 정직 노드는 그 slot 을 전달할 때까지 `(seq, 값, prepared)` 를 계속 보고한다" — 를 **깨는 코드 경로가 최소 네 개** 있다. 그중 하나(C3: in-flight view 의 commit 이 기록되지 않음)는 n=4 에서 서로 다른 블록이 같은 seq 에 전달되는 스케줄까지 구성된다. **반례 가능성 있음.** 이 경로는 베이스라인에서 물려받은 것이고 W=1 에서도 성립한다.
3. fork 고유 문제: `clearAbove` 가 sync 경로에서도 불려서, NewView 가 운명을 정하기 전에 prepared 증거를 지운다(C1). 문서는 이 삭제를 "맞다"고 적었고 테스트가 이 동작을 고정한다. W>1 팔로워는 `MessageBacklog` 재생이 우연히 이를 가려 준다. 이 의존 관계는 어느 문서에도 없다.
4. 테스트는 전부 정직 노드 + 메시지 유실/지연(crash 형 결함)이다. 위조 ViewData, 창 안 equivocation, 선택적 NewView 전송을 W>1 로 넣는 테스트는 **없다.** 모델 검사(TLA+/Ivy)나 기계 증명도 **없다.**
5. **파이프라인 고유의 반례 후보(조정자 요청 항목): 반례 가능성 있음.** 낮은 slot s 가 prepared 가 아니어도 s+1 의 commit 서명이 나가고([view.go:555](SmartBFT/internal/bft/view.go#L555)–[600](SmartBFT/internal/bft/view.go#L600)), view change 는 s 를 B 로 버리면서 s+1 의 인증서도 버린다. 새 view 의 s 가 같은 헤더이면 옛 s+1 인증서가 다시 유효하고, `checkLastDecision` 을 통해 정직 노드가 그것을 전달할 수 있다. W=1 에서는 생기지 않는다. "반례 후보: commit 정족수를 가진 순번의 폐기" 절 참조.

---

## 13. 여러 sequence 가 진행 중일 때 리더가 바뀌면 합의 상태는 어떤 규칙으로 복구되는가

흐름은 ViewChange → ViewData → NewView 세 단계다. 단계별로 실제 코드를 따라간다.

**(1) ViewChange 정족수 → 현재 view 중단.** `processViewChangeMsg` ([viewchanger.go:428](SmartBFT/internal/bft/viewchanger.go#L428)) 가 ViewChange 레코드를 WAL 에 쓰고([viewchanger.go:449](SmartBFT/internal/bft/viewchanger.go#L449)), `Controller.AbortView` 를 부르고([viewchanger.go:453](SmartBFT/internal/bft/viewchanger.go#L453)), 바로 ViewData 를 만든다([viewchanger.go:460](SmartBFT/internal/bft/viewchanger.go#L460)). `AbortView` 는 용량 1 인 채널에 넣고 돌아온다([controller.go:536](SmartBFT/internal/bft/controller.go#L536), [controller.go:1067](SmartBFT/internal/bft/controller.go#L1067)). 즉 **ViewData 를 만드는 시점에 view 고루틴이 멈췄다는 보장이 없다**(C4, §16).

**(2) ViewData 내용.** `prepareViewDataMsg` ([viewchanger.go:478](SmartBFT/internal/bft/viewchanger.go#L478)).
- `last_decision` + 그 서명들: 체크포인트에서 읽는다.
- 단일 필드(`in_flight_proposal`, `in_flight_prepared`): W=1 호환용. W>1 에서는 리스트의 첫 항목과 같아야 한다.
- `repeated InFlightEntry in_flight` (W>1): `getInFlightEntries` ([viewchanger.go:558](SmartBFT/internal/bft/viewchanger.go#L558)) 가 `InFlightData` 에서 `checkpoint+1` 부터 **연속인 구간만**, 최대 W 개를 싣는다. 구멍을 만나면 거기서 끊는다([viewchanger.go:573](SmartBFT/internal/bft/viewchanger.go#L573) `if e.seq != next ... break`).
- 항목 하나는 `proposal` 과 `prepared` 불리언뿐이다. **없는 것**: 리더의 pre-prepare 서명, 2f 개 prepare 인증서, 그 proposal 이 어느 view 에서 prepared 됐는지에 대한 비교. proposal 메타데이터 안에 `ViewId` 가 있지만 선택 규칙은 그것을 보지 않는다.

**(3) 새 리더의 ViewData 검증.** `validateViewDataMsg` ([viewchanger.go:590](SmartBFT/internal/bft/viewchanger.go#L590)): 내가 다음 리더인가, `NextView == currView` 인가, `checkLastDecision` ([viewchanger.go:624](SmartBFT/internal/bft/viewchanger.go#L624)) — last decision 서명 정족수 검증, 그리고 `> mySequence+1` 이면 거절([viewchanger.go:672](SmartBFT/internal/bft/viewchanger.go#L672)) — , `ValidateInFlightEntries` ([viewchanger.go:823](SmartBFT/internal/bft/viewchanger.go#L823)): 개수 ≤ W, `last+1` 부터 연속, 첫 항목 = 단일 필드, W=1 노드는 리스트를 거절하고 W>1 노드는 리스트 없는 단일 필드를 거절. **in-flight 내용의 진위는 검증하지 않는다.** 그 역할은 A2(f+1 명 일치)에 맡겨져 있다.

**(4) 새 리더의 "선택".** `processViewDataMsg` ([viewchanger.go:876](SmartBFT/internal/bft/viewchanger.go#L876)): 정족수가 모이면 `CheckInFlightPrefix` ([viewchanger.go:993](SmartBFT/internal/bft/viewchanger.go#L993)) 를 돌리고, `ok` 이면 서명된 ViewData 묶음을 NewView 로 방송한다. 리더는 값을 고르지 않는다. 증거 묶음을 전달할 뿐이고 값은 결정적 함수가 정한다(단 map 순회 문제는 §14). 주의: 리더는 검사 **후에** 자기 ViewData 를 새로 만들어 넣는다(`myMsg := v.prepareViewDataMsg() // since it might have changed by now`, [viewchanger.go:892](SmartBFT/internal/bft/viewchanger.go#L892)). 리더가 검사한 집합과 NewView 에 실린 집합이 다를 수 있다. 팔로워가 다시 검사하므로 안전성 문제는 아니지만, 리더 자신도 [viewchanger.go:911](SmartBFT/internal/bft/viewchanger.go#L911)에서 자기에게 보낸 NewView 를 다시 검사하므로 실패하면 이미 방송된 NewView 를 리더만 따르지 않는 상태가 생길 수 있다(영향 미확인).

**(5) 팔로워의 NewView 검증.** `validateNewViewMsg` ([viewchanger.go:1090](SmartBFT/internal/bft/viewchanger.go#L1090)): 각 ViewData 의 서명, 서명자 중복, last decision. 한 ViewData 가 `> mySequence+1` 을 주장하면 그 **서명을 확인하기 전에** `Synchronizer.Sync()` 를 부른다([viewchanger.go:1170](SmartBFT/internal/bft/viewchanger.go#L1170)–[1171](SmartBFT/internal/bft/viewchanger.go#L1171)). 그 뒤 `processNewViewMsg` ([viewchanger.go:1293](SmartBFT/internal/bft/viewchanger.go#L1293)) 가 인증된 ViewData 로 같은 함수를 다시 돌린다([viewchanger.go:1309](SmartBFT/internal/bft/viewchanger.go#L1309)).

**(6) 접두사 확정.** 접두사의 proposal 을 낮은 seq 부터 하나씩 `commitInFlightProposal` 로 commit 한다([viewchanger.go:1320](SmartBFT/internal/bft/viewchanger.go#L1320)–[1336](SmartBFT/internal/bft/viewchanger.go#L1336)). 이 함수는 `Phase: PREPARED` 인 임시 View 를 만들어 **prepare 단계를 건너뛰고** 곧바로 Commit 을 서명·방송한다([viewchanger.go:1386](SmartBFT/internal/bft/viewchanger.go#L1386), view 쪽 [view.go:316](SmartBFT/internal/bft/view.go#L316)–[327](SmartBFT/internal/bft/view.go#L327)). 이 Commit 은 **WAL 에도 `InFlightData` 에도 기록되지 않는다**(C3). 하나라도 실패하면 `return` 하고 view 는 바뀌지 않는다. 이미 commit 된 앞쪽은 전달된 채로 남는다.

**(7) 새 view 시작.** NewView 레코드를 WAL 에 쓰고([viewchanger.go:1348](SmartBFT/internal/bft/viewchanger.go#L1348)), `ViewChanged(currView, mySequence+1)` ([viewchanger.go:1362](SmartBFT/internal/bft/viewchanger.go#L1362)) → `Controller.changeView` ([controller.go:466](SmartBFT/internal/bft/controller.go#L466)) → `InFlight.clearAbove(newProposalSequence)` ([controller.go:492](SmartBFT/internal/bft/controller.go#L492)) → `startView`. 새 View 인스턴스는 빈 슬롯으로 시작한다. 접두사 위의 seq 는 새 리더가 처음부터 새로 제안한다.

정리하면 main 의 규칙은 "**접두사를 옛 view 번호로 commit 해서 전달한 다음** 새 view 를 빈 창으로 시작한다"이다. 이전 view 의 proposal 을 새 view 안으로 들고 들어가는(carried proposal) 구조는 **미병합** 브랜치(upstream #784–#811)에만 있다. 논문이 "carried"라는 말을 쓰면 main 과 맞지 않는다.

---

## 14. 규칙 A1 / A2 / B 의 정확한 조건과 구현 분기

전부 `CheckInFlightPrefix` ([viewchanger.go:993](SmartBFT/internal/bft/viewchanger.go#L993)–[1064](SmartBFT/internal/bft/viewchanger.go#L1064)) 안에 있다. `base = maxLastDecisionSequence(messages)` ([viewchanger.go:997](SmartBFT/internal/bft/viewchanger.go#L997)) 이고 `seq = base+1 .. base+depth` 를 순서대로 본다.

seq 하나에 대한 카운터 세 개의 실제 정의(문서의 말이 아니라 코드):

| 카운터 | 증가 조건 | 코드 |
|---|---|---|
| `noInFlightCount` | 그 ViewData 가 seq 에 아무것도 보고하지 않았거나, 보고했지만 `prepared == false` | `if !present \|\| !prepared { noInFlightCount++; continue }` ([viewchanger.go:1013](SmartBFT/internal/bft/viewchanger.go#L1013)) |
| 후보 `possible` | `prepared == true` 인 보고에서만 생긴다(같은 proposal 은 하나로 합침) | [viewchanger.go:1017](SmartBFT/internal/bft/viewchanger.go#L1017)–[1026](SmartBFT/internal/bft/viewchanger.go#L1026) |
| `possible.noArgument` | 그 ViewData 가 seq 에 아무것도 없거나(`!r.present`), 후보와 **같은 proposal** 을 보고(prepared 여부 무관) | [viewchanger.go:1031](SmartBFT/internal/bft/viewchanger.go#L1031), [1035](SmartBFT/internal/bft/viewchanger.go#L1035) |
| `possible.preprepared` | 후보와 같은 proposal 을 보고(**prepared 여부 무관**) | [viewchanger.go:1035](SmartBFT/internal/bft/viewchanger.go#L1035)–[1038](SmartBFT/internal/bft/viewchanger.go#L1038) |

분기 조건(원문 그대로):

- **A2**: `if possible.preprepared < f+1 { continue }` ([viewchanger.go:1044](SmartBFT/internal/bft/viewchanger.go#L1044)) — 통과 조건은 `preprepared ≥ f+1`.
- **A1**: `if possible.noArgument < quorum { continue }` ([viewchanger.go:1047](SmartBFT/internal/bft/viewchanger.go#L1047)) — 통과 조건은 `noArgument ≥ quorum`.
- A1·A2 를 처음 통과한 후보가 `agreed` 가 되고 접두사에 붙는다([viewchanger.go:1050](SmartBFT/internal/bft/viewchanger.go#L1050)–[1056](SmartBFT/internal/bft/viewchanger.go#L1056)).
- **B**: 후보가 없거나 모두 탈락했을 때 `if noInFlightCount >= quorum { return true, prefix, nil }` ([viewchanger.go:1057](SmartBFT/internal/bft/viewchanger.go#L1057)). 접두사는 여기서 끝나고 그 위는 버린다.
- **둘 다 아님**: `return false, nil, nil` ([viewchanger.go:1060](SmartBFT/internal/bft/viewchanger.go#L1060)). 호출자는 그냥 돌아가고(리더 [viewchanger.go:885](SmartBFT/internal/bft/viewchanger.go#L885), 팔로워 [viewchanger.go:1313](SmartBFT/internal/bft/viewchanger.go#L1313)) ViewData 가 더 오거나 타임아웃이 날 때까지 기다린다.
- depth 개를 모두 A 로 채우면 `return true, prefix, nil` ([viewchanger.go:1063](SmartBFT/internal/bft/viewchanger.go#L1063)).

문서·주석과 코드가 어긋나는 곳:

1. **A2 는 "f+1 명이 prepared 를 보고"가 아니다.** 후보를 만드는 데는 prepared 보고 **하나**면 되고, f+1 은 "같은 proposal 을 들고 있는 수"(pre-prepare 만 받은 노드 포함)다. 함수 주석([viewchanger.go:984](SmartBFT/internal/bft/viewchanger.go#L984))의 "a node that delivered it would have left at least f+1 honest nodes reporting it prepared"는 S1 의 필요 조건 설명일 뿐, 코드가 그것을 요구하지는 않는다. 그래서 **Byzantine 노드 하나의 거짓 `prepared=true` + 정직 노드 f 명의 pre-prepare 만으로 A 가 성립한다.** 이것이 C3 스케줄의 출발점이다.
2. **A 와 B 는 배타적이지 않다.** A 를 먼저 보기 때문에 문제가 드러나지 않을 뿐이다(§15 Lemma 1).
3. **다른 proposal 을 prepared 없이 든 보고**는 그 후보의 `noArgument` 에도 안 들어가고 `preprepared` 에도 안 들어간다. `noInFlightCount` 에는 들어간다. 그래서 낡은 항목 하나가 A1 을 깨뜨려 `ok=false` 를 만들 수 있다(§17 사례 3).
4. **후보 순서가 map 순회 순서다.** `messages` 는 Go map 이고 후보 목록은 그 순회 순서로 쌓인다. n=3f+1 에서는 A 를 통과하는 후보가 하나뿐이라 무해하다. n=3f+3 에서는 둘이 통과할 수 있다(§15 가정 항목).
5. in-flight 항목끼리 **view 번호를 비교하지 않는다.** PBFT 는 같은 seq 에서 가장 높은 view 의 prepared 인증서를 고른다. 여기서는 옛 view 의 낡은 prepared 항목과 최신 view 의 항목이 같은 무게다.

W=1 경로는 같은 함수를 `depth=1` 로 부른다([viewchanger.go:944](SmartBFT/internal/bft/viewchanger.go#L944)).

---

## 15. Lemma 1–5: 문장, 증명, 대응 코드, 엄밀성, 숨은 가정

Lemma 문장은 [viewchange-trace.md:343](SmartBFT_Pipeline/docs/notes/viewchange-trace.md#L343)–[349](SmartBFT_Pipeline/docs/notes/viewchange-trace.md#L349) 에 있고, S1/S2/S3 과의 대응표와 논증 요지는 [design-viewchange-multi-inflight.md:175](SmartBFT_Pipeline/docs/notes/design-viewchange-multi-inflight.md#L175)–[191](SmartBFT_Pipeline/docs/notes/design-viewchange-multi-inflight.md#L191) 에 있다. 대응표의 줄 번호는 옛 커밋(`aab360af`) 기준이라 현재 main 과 맞지 않는다. 같은 절 끝에 "각 Lemma 가 성립하는지는 구현 뒤 `TestCheckInFlightPrefix` 의 케이스 표로 **기계적으로 확인**한다"고 적혀 있다. 표 기반 단위 테스트는 열거한 입력 11개에 대한 함수 출력 확인이지 Lemma 의 증명이 아니다. 문서가 이 둘을 섞어 쓰고 있다.

| Lemma | 문서의 문장(요약) | 문서의 근거 | 판정 | 대응 코드 |
|---|---|---|---|---|
| 1 seq 별 배타성 | 임의의 view, seq s 에서 정족수 ViewData 에 대해 A(s) 와 B(s) 는 동시에 성립하지 않는다 | "prepared 를 든 정직 노드가 f+1 명이면 noInFlight ≤ 2f < quorum" (design §14.1 S2 행) | **문장 그대로는 거짓.** 근거는 다른 명제의 스케치 | [viewchanger.go:1013](SmartBFT/internal/bft/viewchanger.go#L1013), [1044](SmartBFT/internal/bft/viewchanger.go#L1044)–[1059](SmartBFT/internal/bft/viewchanger.go#L1059) |
| 2 전달의 접두사성 | 정직 노드가 s 를 전달했다면 모든 s' < s 도 전달했다 | "in-order 게이트" 한 줄 | 코드 구조에서 따라오는 사실. 증명이라기보다 인용. sync 경로는 가정 | [view.go:1304](SmartBFT/internal/bft/view.go#L1304) `tryDeliver`, [view.go:1327](SmartBFT/internal/bft/view.go#L1327) `advanceLow`, [viewchanger.go:1320](SmartBFT/internal/bft/viewchanger.go#L1320)–[1331](SmartBFT/internal/bft/viewchanger.go#L1331) |
| 3 보존 충분성 | 어떤 정직 노드가 s 를 전달했을 가능성이 있으면 A(s) 가 성립하고 접두사 규칙은 s 를 같은 값으로 보존한다 | "(Lemma 1 + 초안 1)" + S1 행 | **주장.** 결론이 틀렸고 전제가 코드와 안 맞음 | `CheckInFlightPrefix`, `commitInFlightProposal` |
| 4 폐기 안전성 | 처음 B 가 성립하는 s 이후는 어떤 정직 노드도 전달하지 않았다. D1 로 인증서를 파기하면 새 view 에서 다른 값이 전달돼도 두 정직 노드가 다른 값을 전달하지 않는다 | "(Lemma 2)" | **주장.** Lemma 3 의 대우에 의존. "인증서 파기"는 정직 노드의 메모리에만 해당 | [controller.go:492](SmartBFT/internal/bft/controller.go#L492), [util.go:335](SmartBFT/internal/bft/util.go#L335) |
| 5 W=1 환원 | W=1 에서 접두사 길이 ≤ 1, D1 은 기존 `InFlightData.clear` 와 동일, D2 는 공허, ViewData 바이트 동일 | 없음 | **한 구절이 문서 스스로 틀렸다고 정정함.** 나머지는 테스트로만 확인 | [viewchanger.go:944](SmartBFT/internal/bft/viewchanger.go#L944), `clearAbove` |
| 정리 | Lemma 2–4 로부터 전달 기준 안전성이 성립. 라이브니스는 별도 | 한 문장 | **주장.** view 번호에 대한 귀납이 없음 | — |

Lemma 별 상세.

**Lemma 1.** 코드의 A 와 B 는 동시에 성립할 수 있다. n=4, f=1, quorum=3 에서 ViewData 4개가 `{b: (p, prepared), h1: (p, 미prepared), h2: (p, 미prepared), h3: 없음}` 이면 `preprepared = 3 ≥ 2`, `noArgument = 4 ≥ 3` 이라 A 가 성립하고, `noInFlightCount = 3 ≥ 3` 이라 B 도 성립한다. 코드가 A 를 먼저 보므로 결과는 결정적이고 안전성에는 영향이 없다. 하지만 "A 와 B 는 배타적"이라는 문장은 ViewData 가 정확히 정족수 개일 때만 참이다. 리더는 첫 검사가 실패하면 ViewData 를 더 받아 다시 검사하므로([viewchanger.go:885](SmartBFT/internal/bft/viewchanger.go#L885)–[888](SmartBFT/internal/bft/viewchanger.go#L888)) 정족수보다 많은 집합이 실제로 생긴다. 문서의 근거는 "정직 f+1 명이 prepared"를 가정한 것이지 "A(s) 성립"을 가정한 것이 아니다. 코드의 A 는 prepared 보고 하나만 요구한다. `TestCheckInFlightPrefix` 에 A·B 동시 성립 케이스가 있는지는 케이스 설명문만 보았고 입력을 하나씩 계산해 보지는 않았다 — **미확인**.

**Lemma 2.** View 안에서는 `tryDeliver` 가 low 부터만 전달한다. view change 경로는 `seq != mySequence+1` 이면 중단한다. 남는 경로는 sync 다. `Synchronizer.Sync()` 가 순서대로, 서명이 검증된 결정만 반영한다는 것은 애플리케이션(Fabric) 쪽 책임이고 문서는 이를 가정으로 적지 않았다. 또 하나: `checkLastDecision` 의 "한 칸 앞선 last decision 을 검증 후 전달" 경로([viewchanger.go:708](SmartBFT/internal/bft/viewchanger.go#L708)–[729](SmartBFT/internal/bft/viewchanger.go#L729), 팔로워 쪽 [viewchanger.go:1216](SmartBFT/internal/bft/viewchanger.go#L1216)–[1237](SmartBFT/internal/bft/viewchanger.go#L1237))도 전달 경로다. 이 경로는 순서는 지키지만 "서명 정족수가 붙은 proposal 이면 전달"이므로, 서명 정족수의 유일성이 깨지면 같이 깨진다(아래 "반례 후보: commit 정족수를 가진 순번의 폐기").

**Lemma 3.** 문제 세 가지.
- 결론 "A(s) 가 성립한다"가 틀렸다. v 를 전달한 노드가 있어도 `Q = {h1: (v, prepared), h2: (v, prepared), b: (q, prepared)}` 이면 v 는 `noArgument = 2 < 3` 으로 A1 탈락, q 는 `preprepared = 1` 로 A2 탈락, B 는 `noInFlight = 0` 으로 탈락 → `ok=false`. 코드가 줄 수 있는 것은 "다른 값이 A 로 뽑히지 않고 B 도 성립하지 않는다"까지다. Lemma 는 "보존되거나 view change 가 끝나지 않는다"로 다시 써야 한다. 그러면 라이브니스가 별도 문제로 남는다는 점이 드러난다.
- 전제 "commit 한 2f+1 중 f+1 정직 노드가 WAL 에 PP+C 를 기록해 `prepared=true` 로 보고한다"(S1 행)가 코드와 맞지 않는 경로가 네 개 있다(§16 C1–C4).
- "전달했을 가능성이 있으면"이 정의되지 않았다. commit 인증서가 존재하는 경우를 뜻하는지, 정직 노드가 실제로 전달한 경우만 뜻하는지에 따라 Lemma 4 의 범위가 달라진다.

**Lemma 4.** "B 가 성립하면 그 seq 는 아무도 전달하지 않았다"는 Lemma 3 의 대우라서 같은 전제에 의존한다. "D1 로 인증서를 모두 파기"는 정직 노드가 **자기 메모리의 `InFlightData`** 를 지우는 것뿐이다. 이미 방송된 commit 서명은 Byzantine 노드와 네트워크에 남는다. `MessageBacklog` 와 WAL 레코드도 그대로 남는다(§18). 그리고 실제 구현은 D1 을 "NewView 의 A/B 판정 뒤"가 아니라 **모든 view 시작 경로**(sync 포함)에 걸었다. 문서 [design-viewchange-multi-inflight.md:38](SmartBFT_Pipeline/docs/notes/design-viewchange-multi-inflight.md#L38) 은 sync 무결과 경로의 삭제가 "맞다"고 적었지만, 그 시점에는 어떤 정족수도 그 seq 가 버려도 된다고 판정한 적이 없다.

**Lemma 5.** "D1 은 기존 `InFlightData.clear` 와 동일"은 같은 문서의 뒤쪽([viewchange-trace.md:362](SmartBFT_Pipeline/docs/notes/viewchange-trace.md#L362))이 "전제가 틀렸다 — baseline 의 abortView 는 `InFlightData` 를 건드리지 않는다"고 정정한다. Lemma 문장은 고쳐지지 않았다. "ViewData 바이트 동일"과 "W=1 에서 `clearAbove` 가 no-op"은 테스트(문서가 드는 `TestMessageHistogramMatchesBaseline`, `TestCheckInFlightPrefix` 의 "depth one is the sequential check" 케이스)로만 확인된다. 증명은 없다.

**정리.** "Lemma 2–4 로부터"라는 한 문장이다. view 를 가로지르는 귀납(모든 view v' > v 에서 값이 유지된다)이 없다. PBFT 의 안전성 증명에서 핵심인 부분이다.

### 적히지 않은 가정

1. **n = 3f+1.** 문서의 셈은 전부 2f+1 / 3f+1 이다. 코드는 임의의 n 을 받는다(`computeQuorum`, [util.go:179](SmartBFT/internal/bft/util.go#L179): f = (n−1)/3, quorum = ⌈(n+f+1)/2⌉). A 를 통과하는 후보가 유일하려면 `quorum + (f+1) > n` 이어야 한다. n=3f+1, 3f+2 에서는 참이고 **n=3f+3 에서는 거짓**이다. n=6 (f=1, quorum=4) 에서 `{p prepared 1 + p 보유 1, q prepared 1 + q 보유 1, 없음 2}` 이면 p, q 둘 다 `preprepared = 2 ≥ 2`, `noArgument = 4 ≥ 4` 다. 어느 쪽이 뽑히는지는 Go map 순회 순서에 달려 있어 리더와 팔로워가 다른 값을 고를 수 있다. 두 값 모두 정족수 commit 을 얻지는 못하므로(정직 5 명이 3:2 로 갈림) 내가 구성한 범위에서는 안전성 위반이 아니라 view change 실패다. 실제 도달 스케줄의 실행 검증은 **미확인**.
2. **서명 위조 불가, ViewData 는 서명됨.** `validateNewViewMsg` 가 검증한다. 문서에 가정으로 적혀 있지는 않다.
3. **in-flight 항목은 무인증.** `prepared` 플래그는 자기 신고다. A2 가 이를 보완한다고 하지만 A2 는 prepared 보고 f+1 개가 아니라 보유 보고 f+1 개다(§14).
4. **commit 서명 전에 prepared 증거가 내구적으로 기록되고, 전달 전까지 지워지거나 바뀌지 않는다.** 논증 전체의 핵심 전제인데 Lemma 문장에 없다. §16 에서 깨지는 경로를 든다.
5. **정직 노드는 (view, seq) 당 한 번만 prepare/commit 한다.** 대응표가 "Lemma 초안 4"로 인용한다. 코드에서는 **View 인스턴스 하나 안에서만** 참이다([view.go:651](SmartBFT/internal/bft/view.go#L651) `storePrePrepare`). 같은 view 번호로 인스턴스가 다시 만들어지면 빈 슬롯에서 시작한다([util.go:465](SmartBFT/internal/bft/util.go#L465): WAL 복원은 `sync.Once`).
6. **ViewData 를 만들 때 view 가 이미 멈춰 있다.** `AbortView` 가 비동기라 보장되지 않는다(C4).
7. **헤더 체이닝.** 창 안에서 k+1 은 k 의 헤더 해시를 참조한다. Lemma 어디에도 이 사실이 쓰이지 않는다. 그래서 "s 를 같은 헤더의 다른 proposal 로 바꾸면 폐기된 s+1 의 인증서가 다시 유효해진다"는 경우가 논증에서 빠졌다.
8. **리더 로테이션 off.** `PipelineDepthMax > 1` 은 `LeaderRotation` 과 함께 쓸 수 없다([config.go:217](SmartBFT/pkg/types/config.go#L217)). 로테이션 경로의 `changeView` ([controller.go:702](SmartBFT/internal/bft/controller.go#L702)) 가 창과 충돌하는지 따져 볼 필요가 없게 만든 설정 제약이다. 논증에 가정으로 적혀야 하고, 로테이션이 주던 성질(검열 저항, blacklist)을 잃는다는 점도 논문에 적어야 한다.
9. **모든 노드의 depth 가 같다.** `ValidateInFlightEntries` 가 섞인 ViewData 를 거절한다. 적응형 depth(feat 7)가 노드마다 다른 유효 depth 를 만들 때의 논증은 이 문서 범위에서 **미확인**.
10. **라이브니스의 부분 동기 가정.** 문서가 "별도"라고만 적었다. 증명도 스케치도 없다.

---

## 16. 결정된 블록이 view change 뒤에 다른 블록으로 바뀌지 않는다는 보장

### 코드가 실제로 지지하는 논증 (slot 별)

문서에는 이 형태로 적혀 있지 않다. 코드에서 내가 재구성한 것이다.

정직 노드 h 가 seq s (s > base) 에 값 v 를 전달했다고 하자. commit 서명자 집합 C (|C| ≥ 2f+1) 와 ViewData 집합 Q (|Q| = m ≥ 2f+1) 는 n = 3f+1 에서 정직 노드를 m−2f 명 이상 공유한다. 이들이 모두 `(s, v, prepared)` 를 보고하면
- `noInFlightCount ≤ 2f < quorum` 이므로 B 가 성립하지 않고,
- v 가 아닌 후보 p' 는 `noArgument ≤ 2f < quorum` 이므로 A1 을 통과하지 못한다.

따라서 s 에는 v 가 보존되거나 `ok=false` 로 view change 가 멈춘다. 이 논증은 **가장 낮은 slot 뿐 아니라 창의 모든 slot** 에 같은 모양으로 적용된다. 낮은 slot 이 먼저 A 로 통과해야 위 slot 을 보게 되지만, h 가 s 를 전달했다면 그 아래도 전달했으므로(Lemma 2) 아래 slot 에도 같은 논증이 선다.

전제는 네 개다.

- **P1**: 정직 노드는 commit 서명을 내보내기 전에 `(s, v, prepared)` 를 `InFlightData` 와 WAL 에 올린다.
- **P2**: 그 항목은 그 노드가 s 를 전달할 때까지 지워지지도, 다른 proposal 로 바뀌지도 않는다.
- **P3**: ViewData 를 만든 뒤에는 옛 view 의 commit 서명을 새로 내보내지 않는다.
- **P4**: ViewData 가 싣는 범위 `[checkpoint+1, checkpoint+W]` 가 그 노드가 commit 서명한 모든 미전달 seq 를 덮는다.

P4 는 성립한다. 노드는 `[low, low+W)` 안의 seq 만 처리하고([view.go:557](SmartBFT/internal/bft/view.go#L557)), 처리된 seq 는 창의 접두사를 이룬다(같은 함수의 gap 처리). 창 위의 메시지는 받아 두기만 한다([util.go:742](SmartBFT/internal/bft/util.go#L742)–[744](SmartBFT/internal/bft/util.go#L744) 주석, [view.go:434](SmartBFT/internal/bft/view.go#L434)). 이 방향의 반례 시도("뒤처진 팔로워가 low+W 위의 seq 에 commit 을 보내고 ViewData 에서는 빠뜨린다")는 **이 경로가 막는다.**

P1–P3 은 아래 경로에서 깨진다.

### C3. in-flight view 의 commit 서명이 기록되지 않는다 (P1 위반) — 반례 가능성 있음

`commitInFlightProposal` ([viewchanger.go:1386](SmartBFT/internal/bft/viewchanger.go#L1386)) 은 `Phase: PREPARED` 인 임시 View 를 만들고, 서명을 만들어([viewchanger.go:1478](SmartBFT/internal/bft/viewchanger.go#L1478)) Commit 메시지를 방송하게 한다. view 쪽은 슬롯을 바로 `slotPrepared` 로 둔다([view.go:316](SmartBFT/internal/bft/view.go#L316)–[327](SmartBFT/internal/bft/view.go#L327)). `stepPrepares` 를 지나지 않으므로 `State.Save(Commit)` ([view.go:918](SmartBFT/internal/bft/view.go#L918)) 이 불리지 않는다. viewchanger.go 의 `State.Save` 는 ViewChange 레코드([viewchanger.go:449](SmartBFT/internal/bft/viewchanger.go#L449))와 NewView 레코드([viewchanger.go:1348](SmartBFT/internal/bft/viewchanger.go#L1348)) 둘뿐이고, `InFlight` 접근은 읽기 둘뿐이다([viewchanger.go:480](SmartBFT/internal/bft/viewchanger.go#L480), [569](SmartBFT/internal/bft/viewchanger.go#L569)). 즉 **정직 노드가 commit 서명을 내보내고도 다음 view change 에서 "prepared 아님"이라고 보고한다.**

스케줄 (n=4, f=1, quorum=3, 로테이션 없음, 리더 = `nodes[view % n]` ([util.go:89](SmartBFT/internal/bft/util.go#L89)–[90](SmartBFT/internal/bft/util.go#L90)). 노드 1, 3, 4 정직, 노드 2 Byzantine. W=1 로도 성립):

1. view 0, 리더 1 이 seq s 에 p 를 pre-prepare. 노드 1, 3 은 p 를 기록(prepared 아님). 노드 4 는 못 받음. 노드 2 는 prepare 를 내지 않음.
2. view 1 로 view change. 리더는 노드 2. 노드 2 가 NewView 에 넣는 ViewData: `1: (p, 미prepared)`, `3: (p, 미prepared)`, `2: (p, prepared)` (거짓 신고). `CheckInFlightPrefix`: 후보 p, `preprepared = 3 ≥ f+1`, `noArgument = 3 ≥ quorum` → A, 접두사 `[p]`.
3. 노드 1, 3, 4 가 `commitInFlightProposal(p)` 를 돌려 Commit 서명을 방송. WAL 기록 없음, prepared 플래그 없음.
4. 노드 4 는 1, 3 의 commit 을 받아 자기 것과 합쳐 3 개 → **p 를 s 에 전달.** 노드 4 가 보내는 메시지는 지연된다. 노드 2 는 commit 을 누구에게도 보내지 않는다. 노드 1, 3 은 commit 2 개뿐이라 타임아웃([viewchanger.go:1524](SmartBFT/internal/bft/viewchanger.go#L1524) 의 `checkIfTimeout` 분기)으로 실패하고 view 는 바뀌지 않는다.
5. view 2 로 view change. 리더는 노드 3. ViewData: `1: (p, 미prepared)`, `3: (p, 미prepared)`, `2: 없음`. 후보 없음, `noInFlightCount = 3 ≥ quorum` → **B**, 접두사 없음.
6. 노드 3 이 view 2 에서 s 에 새 proposal p'' 를 제안. 노드 1, 2, 3 이 commit → 노드 1, 3 이 **p'' 를 s 에 전달.** 노드 4 는 p 를 들고 있다.

노드 1, 3 은 같은 seq 에 p 와 p'' 두 블록의 commit 서명을 냈다. 문서의 S1 논증("commit 한 정직 노드가 WAL 에 PP+C 를 기록")은 정상 경로만 본 것이다. 이 경로는 베이스라인에서 물려받았다. upstream 은 이 경로를 없애고 proposal 을 새 view 안으로 들고 들어가도록 다시 설계했다(#784–#811, **미병합**). upstream 이 그렇게 바꾼 이유가 이 문제인지는 커밋 제목만 보았으므로 **미확인**이다. 실행으로 재현하지 않았다.

### C1. `clearAbove` 가 sync 경로에서 prepared 증거를 지운다 (P2 위반, fork 고유)

`Controller.changeView` 는 모든 view 시작 경로에서 `c.InFlight.clearAbove(newProposalSequence)` 를 부른다([controller.go:492](SmartBFT/internal/bft/controller.go#L492)). sync 경로도 `changeView` 로 끝난다([controller.go:636](SmartBFT/internal/bft/controller.go#L636)–[649](SmartBFT/internal/bft/controller.go#L649)). sync 가 아무것도 못 가져온 경우 인자는 중단된 view 의 low 다([controller.go:648](SmartBFT/internal/bft/controller.go#L648)). `changeView` 의 조기 반환 가드([controller.go:476](SmartBFT/internal/bft/controller.go#L476)–[480](SmartBFT/internal/bft/controller.go#L480))는 view 가 멈춰 있으면(`stopped`) 적용되지 않는다. view change 중에는 view 가 멈춰 있고, view change 타임아웃마다 `Synchronizer.Sync()` 가 불린다([viewchanger.go:283](SmartBFT/internal/bft/viewchanger.go#L283)). 따라서 **view change 가 한 번이라도 타임아웃되면, 그 노드는 low 위의 prepared 항목(자기가 commit 서명을 낸 것 포함)을 NewView 판정 없이 지운다.** sync 가 결정을 S 까지 가져온 경우에도 S+1 위는 지운다.

- 문서는 이 삭제를 의도된 것으로 적었다: [decisions-2026-11-04.md:56](SmartBFT_Pipeline/docs/notes/decisions-2026-11-04.md#L56)–[65](SmartBFT_Pipeline/docs/notes/decisions-2026-11-04.md#L65), [design-viewchange-multi-inflight.md:38](SmartBFT_Pipeline/docs/notes/design-viewchange-multi-inflight.md#L38) ("그 위 항목은 그 인스턴스의 슬롯이므로 삭제가 맞음").
- 테스트가 이 동작을 고정한다: `TestInFlightClearedAfterSyncAndViewChange` ([controller_window_internal_test.go:479](SmartBFT/internal/bft/controller_window_internal_test.go#L479)) 의 "sync caught up with the lowest only" 케이스는 prepared 인 p+1, p+2 가 `{p+1}` 로 줄어드는 것을 **기대값**으로 둔다.
- 가려 주는 장치: W>1 팔로워는 같은 view 번호로 다시 시작한 인스턴스가 첫 `doPhase` 에서 `MessageBacklog` 를 재생한다([view.go:507](SmartBFT/internal/bft/view.go#L507), [view.go:523](SmartBFT/internal/bft/view.go#L523)). 보관된 pre-prepare 와 prepare 들이 다시 처리되면서 `State.Save` 가 항목을 되살린다. 이 의존 관계는 어느 문서에도 없고 어느 테스트도 확인하지 않는다. 백로그는 다른 view 번호의 메시지가 오면 통째로 비워진다([backlog.go:62](SmartBFT/internal/bft/backlog.go#L62)–[63](SmartBFT/internal/bft/backlog.go#L63)).
- 가려지지 않는 경우: **옛 리더.** 리더는 자기 pre-prepare 를 `ProcessMessages` 로 받지 않으므로 백로그에 없다.

스케줄 (n=4, f=1, W ≥ 2. 노드 1 = L 정직·view 0 리더, 노드 2 = b Byzantine, 노드 3 = g 정직, 노드 4 = h 정직. low, s = low+1):

1. view 0. L 이 low 에 p, s 에 v 를 제안. h 와 b 는 받고 g 는 아무것도 못 받는다. L, h, b 가 prepare 를 교환. L 과 h 는 두 slot 모두 prepared → Commit 레코드 → commit 방송. h 는 L, b 의 commit 을 받아 **p, v 를 전달.** h→L 메시지는 지연, b 는 L 에게 commit 을 안 보낸다. L 은 `(low, p, prepared)`, `(s, v, prepared)` 를 들고 미전달.
2. g 와 b 가 ViewChange(1) 을 보낸다. L 은 `quorum−1 = 2` 개를 받아([viewchanger.go:433](SmartBFT/internal/bft/viewchanger.go#L433)) view 0 을 중단하고 ViewData 를 view 1 리더 b 에게 보낸다. b 는 버린다.
3. b 가 NewView 를 내지 않는다. L 의 view changer 가 타임아웃: `Synchronizer.Sync()` + `StartViewChange(1, false)` ([viewchanger.go:283](SmartBFT/internal/bft/viewchanger.go#L283)–[284](SmartBFT/internal/bft/viewchanger.go#L284)).
4. L 의 `Controller`: sync 가 새 결정을 못 가져온다(h 는 닿지 않는다). `changeView(0, low, ·)` — view 가 멈춰 있으므로 가드를 지나 `clearAbove(low)` → **`(s, v, prepared)` 삭제.** 이어서 `startView(low)`: 컨트롤러의 view 번호는 아직 0 이고 L 이 리더이므로 빈 View 가 리더로 뜬다.
5. view 2 로 view change. 리더는 g. ViewData: L `[(low, p, prepared)]` (s 없음), g 없음, b `[(low, p, 미prepared)]` (s 없음). low: 후보 p, `preprepared = 2`, `noArgument = 3` → A. s: 전원 없음 → `noInFlightCount = 3` → **B**. 접두사 `[p]`.
6. L, g, b 가 p 를 low 에 commit·전달(h 와 일치). view 2 가 s 에서 시작. g 가 s 에 새 v° 를 제안, L, g, b 가 commit → L, g 가 **v° 를 s 에 전달.** h 는 v 를 전달했다.

4단계에서 L 이 다시 뜬 view 0 인스턴스로 low 에 새 proposal 을 내면(풀에 p 의 요청이 남아 있고 `startView` 가 예약을 푼다) `StoreProposalAt` 이 `(low, p, prepared)` 를 `(새 proposal, 미prepared)` 로 덮는다([util.go:269](SmartBFT/internal/bft/util.go#L269)). 그러면 low 에서도 같은 일이 난다. 이것은 아래 C2 이고 베이스라인에서 물려받은 경로다. `clearAbove` 는 재제안이 없어도 s 의 증거를 지운다는 점에서 fork 가 **새로 더한** 손실이다.

판정: **반례 가능성 있음**(옛 리더가 증거를 잃는 경우). 실행으로 재현하지 않았다. 팔로워만 증거를 잃는 변형은 백로그 재생이 막는 것으로 보이며, 재생이 끝나기 전에 view 가 다시 중단되는 경합의 완전한 스케줄은 **미확인**이다. **미병합** 브랜치에서는 `changeView` 가 `minStartView` 로 일찍 돌아가는 경로가 있으나, 타임아웃 시점에 `clearAbove` 까지 가는지는 **미확인**.

### C2. 같은 view 번호로 다시 뜬 인스턴스가 다른 pre-prepare 를 받는다 (P2 위반, 물려받음)

"seq 당 pre-prepare 하나"는 View 인스턴스의 슬롯에만 있는 규칙이다([view.go:651](SmartBFT/internal/bft/view.go#L651)). `processProposal` 은 기존 `InFlightData` 나 WAL 과 비교하지 않고 저장한다([view.go:820](SmartBFT/internal/bft/view.go#L820)). `StoreProposalAt` 은 항목을 바꾸고 prepared 를 지운다([util.go:269](SmartBFT/internal/bft/util.go#L269)–[279](SmartBFT/internal/bft/util.go#L279)). 같은 view 번호로 인스턴스가 다시 뜨는 경로는 (i) view change 타임아웃 → sync → `changeView` (위 C1 과 같은 경로), (ii) 잘못된 proposal 을 받았을 때 `Complain` + `Sync` + `stop` ([view.go:793](SmartBFT/internal/bft/view.go#L793)–[796](SmartBFT/internal/bft/view.go#L796)) 이다. 파이프라인은 (ii) 에 새 계기를 더한다: s 가 prepared 인 상태에서 s+1 에 잘못된 pre-prepare 를 받으면 view 전체가 멈추고 다시 뜬다.

- W=1 (백로그 없음): Byzantine 리더가 p 에 commit 서명을 받은 뒤 정직 노드들의 인스턴스를 다시 뜨게 하고 같은 (view, seq) 에 p' 를 보내면 받아들여진다. 스케줄 초안: 리더 L Byzantine, 노드 2, 3 이 p 에 prepared·commit, 노드 4 가 p 를 전달하고 느림. 2, 3 이 complain 하지만 정족수 미달, 타임아웃 → sync 무결과 → view 재시작 → L 이 p' 전송 → 2, 3, L 이 p' commit. **반례 가능성 있음**(코드 읽기만, 베이스라인 동작).
- W>1 팔로워: 백로그 재생이 옛 pre-prepare 를 먼저 넣어 "먼저 온 것이 이긴다"가 유지된다. 백로그에 그 pre-prepare 가 없는 경우의 도달 가능성은 **미확인**.
- upstream #766, #777, #808 이 이 재시작을 다룬다(**미병합**).

### C4. `AbortView` 가 비동기다 (P3 위반)

`processViewChangeMsg` 는 `AbortView` 직후 ViewData 를 만든다([viewchanger.go:453](SmartBFT/internal/bft/viewchanger.go#L453), [460](SmartBFT/internal/bft/viewchanger.go#L460)). `AbortView` 는 채널에 넣고 돌아오므로([controller.go:536](SmartBFT/internal/bft/controller.go#L536)) view 고루틴이 그 사이 `stepPrepares` 를 끝내고 commit 을 내보낼 수 있다. 그 commit 은 이미 만들어진 ViewData 에 없다. 창이 넓을수록 한 번의 `doPhase` 가 건드리는 slot 이 많아 틈이 커진다. upstream #744–#746 이 view 를 컨트롤러 루프를 거치지 않고 직접 중단하고, 기록하는 동안 view 를 붙잡도록 바꿨다(**미병합**: main 이 따라간 upstream 은 #742 까지이고 #744 이후는 `wt-sync-upstream` 에만 있다). 이 경합만으로 안전성 위반까지 가는 스케줄은 만들지 못했다 — **미확인**.

### 한 노드만 결정한 경우

- h 의 ViewData 가 Q 에 들어가면 `base` 가 h 의 last decision 이 된다. 한 칸 뒤진 노드는 서명 검증 후 전달하고([viewchanger.go:708](SmartBFT/internal/bft/viewchanger.go#L708)–[729](SmartBFT/internal/bft/viewchanger.go#L729)), 두 칸 이상 뒤진 리더는 그 ViewData 를 거절한다([viewchanger.go:672](SmartBFT/internal/bft/viewchanger.go#L672)).
- h 가 Q 에 없으면 위 slot 별 논증이 유일한 보호다. P1–P3 이 깨지면 보호가 없다(C1, C3 의 스케줄이 모두 이 경우다).

### 구멍 위의 slot

s 에서 B 가 성립하면 s 위는 보지 않고 버린다. Deliver 기준으로는 Lemma 2 가 이를 정당화한다. 그러나 s+1 에 **commit 인증서가 이미 완성된 경우**에도 버린다. 이 경우는 따로 다룬다("반례 후보: commit 정족수를 가진 순번의 폐기").

---

## 17. 일부 노드만 prepare/commit 증거를 가진 경우 새 리더는 어떤 값을 고르는가

먼저 사실 하나. 새 리더는 값을 "고르지" 않는다. 리더와 팔로워가 같은 함수 `CheckInFlightPrefix` 를 각자 돌린다. 접두사 뒤의 seq 에는 리더가 요청 풀에서 새 배치를 만들어 제안한다. 버려진 proposal 을 다시 제안해야 한다는 규칙도, 다르게 제안해야 한다는 규칙도 없다.

판정에 쓰이는 수는 seq 마다 셋이다([viewchanger.go:1013](SmartBFT/internal/bft/viewchanger.go#L1013)–[1038](SmartBFT/internal/bft/viewchanger.go#L1038)).
- `noInFlightCount`: 그 seq 에 항목이 없거나 **prepared 가 아닌** 보고 수.
- 후보 p 의 `preprepared`: p 를 (prepared 여부와 무관하게) 들고 있다는 보고 수.
- 후보 p 의 `noArgument`: 항목이 없거나 p 를 들고 있다는 보고 수. **다른 proposal 을 prepared 아닌 상태로 든 보고는 어디에도 세지 않는다.**

후보는 prepared 보고가 하나라도 있는 proposal 뿐이다. 아래는 n=4, f=1, quorum=3 기준이다.

| 경우 | ViewData 예 | 결과 | 평가 |
|---|---|---|---|
| (a) prepared 가 정직 f+1 이상 | `{h1: v✓, h2: v✓, x: 없음 또는 v}` | A, v 유지 | 정상 |
| (a') 같은데 한 보고가 다른 값의 prepared | `{h1: v✓, h2: v✓, b: q✓}` | v: `noArgument=2` 탈락, q: `preprepared=1` 탈락, `noInFlight=0` → `ok=false` | 안전. 리더가 ViewData 를 더 기다린다. Byzantine 한 명이 view change 를 늦출 수 있다 |
| (b) prepared 한 명 + 같은 값 보유 f 명 이상 | `{x: v✓, h2: v, h3: 없음}` | `preprepared=2`, `noArgument=3` → A | **x 가 Byzantine 이어도 A.** "prepared 가 f+1" 이 아니라 "보유가 f+1" 이다. 이 값은 정직 노드가 검증한 proposal 이라 validity 는 지켜지지만, 이어지는 `commitInFlightProposal` 이 C3 의 출발점이다 |
| (c) prepared 한 명, 나머지 없음 | `{x: v✓, h2: 없음, h3: 없음}` | `preprepared=1` 탈락, `noInFlight=2 < 3` → `ok=false`. 네 번째 ViewData 가 "없음"이면 `noInFlight=3` → B | 정상 경로에서 정직 노드로는 생기지 않는다(prepared 가 되려면 다른 두 노드의 prepare 가 필요). C1 로 증거가 지워진 뒤에는 생긴다 |
| (d) 아무도 prepared 아님 | `{h1: v, h2: v, h3: v}` | 후보 없음, `noInFlight=3` → **B, 버림** | 세 정직 노드가 같은 proposal 을 들고 있어도 버린다. 이 slot 위에 commit 인증서가 있어도 같이 버린다("반례 후보" 절) |
| (e) 서로 다른 view 에서 온 다른 proposal | `{h1: p✓(view v 의 잔재), h2: q✓, h3: q✓}` | p: `preprepared=1` 탈락, q: `noArgument=2` 탈락, `noInFlight=0` → `ok=false` | 안전 위반은 아니다. **view 번호 비교가 없어서** 정직 노드 셋만으로 view change 가 멈춘다(아래) |
| (f) 창의 구멍 | s: 정족수가 prepared 아님, s+1: prepared | s 에서 B → 접두사 끝, s+1 은 보지 않음 | 설계 의도(D1). s+1 에 commit 인증서가 있을 수 있다 |
| (g) A 와 B 동시 성립 | `{b: p✓, h1: p, h2: p, h3: 없음}` | 코드가 A 를 먼저 본다 → p 유지 | Lemma 1 과 어긋남. 결과는 결정적 |
| (h) n=3f+3 에서 A 후보 둘 | n=6: `{p✓, p, q✓, q, 없음, 없음}` | 둘 다 A 통과. 먼저 순회된 쪽이 뽑힘([viewchanger.go:1042](SmartBFT/internal/bft/viewchanger.go#L1042)–[1052](SmartBFT/internal/bft/viewchanger.go#L1052), 후보 순서는 map 순회 순서) | 리더와 팔로워가 다른 접두사를 계산할 수 있다. n=4, 7, 10 에서는 생기지 않는다 |

표기: `v✓` = v 를 prepared 로 보고, `v` = v 를 prepared 아닌 상태로 보고.

**(e) 를 풀어 쓴다 — 라이브니스 반례 후보.** `clearAbove(seq)` 는 seq 자리의 항목을 일부러 남긴다([util.go:331](SmartBFT/internal/bft/util.go#L331)–[334](SmartBFT/internal/bft/util.go#L334)). 그 항목이 어느 view 의 것인지는 판정에 쓰이지 않는다. PBFT 는 prepared 인증서 중 view 번호가 가장 높은 것을 고른다. 여기에는 그 규칙이 없다.

1. view v: h1 만 p 를 prepared (h2, h3 의 prepare 와 b 의 prepare 를 받음). h2, h3 는 서로의 prepare 만 받아 prepared 아님. h1 이 보내는 메시지는 지연.
2. view v+1 로 변경, Q = {h2, h3, b}: 전원 prepared 아님 → B. 새 리더가 s 에 q 를 제안. h2, h3 가 q 를 prepared 하고 commit 을 보냈으나 b 가 commit 을 안 보내 정족수 미달. h1 은 `(s, p, prepared)` 를 그대로 든다.
3. b 가 침묵. view v+2 로 변경. h1 이 복귀. ViewData = `{h1: p✓, h2: q✓, h3: q✓}` → `ok=false`. b 는 ViewData 를 보내지 않는다.
4. 타임아웃 → view v+3. 각 노드의 `InFlightData` 는 바뀌지 않았으므로 같은 ViewData, 같은 결과.

이 정지가 영구적인지는 **미확인**이다. 타임아웃마다 sync → `changeView` 로 옛 view 인스턴스가 다시 뜨고(C1/C2 의 경로), 그 인스턴스에서 리더가 s 에 다시 제안하면 h1 의 항목이 덮여 풀릴 수 있다. 풀린다면 그것은 C2 의 "덮어쓰기"에 기대는 것이다. 어느 쪽이든 문서에는 이 경우의 논의가 없다. 베이스라인(W=1)도 같은 판정식을 쓴다.

---

## 18. `clearAbove(newProposalSequence)` 가 지우는 것과 지우지 않는 것

`clearAbove` 는 `InFlightData.entries` 에서 **키가 인자보다 큰 항목만** 지운다([util.go:335](SmartBFT/internal/bft/util.go#L335)–[347](SmartBFT/internal/bft/util.go#L347)). 그 밖의 어떤 상태도 건드리지 않는다. 호출 지점은 `Controller.changeView` 한 곳이다([controller.go:492](SmartBFT/internal/bft/controller.go#L492)). `changeView` 는 WAL 에 아무것도 쓰지 않는다([controller.go:466](SmartBFT/internal/bft/controller.go#L466)–[500](SmartBFT/internal/bft/controller.go#L500)).

view 가 바뀔 때 각 상태가 어떻게 되는지 정리한다.

| 상태 | 정리 여부 | 근거 |
|---|---|---|
| `InFlightData` 의 seq > 새 low | 지움 | [controller.go:492](SmartBFT/internal/bft/controller.go#L492) |
| `InFlightData` 의 seq = 새 low | **남김(의도)**. prepared 플래그와 옛 view 의 proposal 그대로 | [util.go:331](SmartBFT/internal/bft/util.go#L331)–[334](SmartBFT/internal/bft/util.go#L334) |
| `InFlightData` 의 seq < 새 low | `clearAbove` 는 안 건드림. 전달 시 `pruneDelivered`, sync 시 `clearUpTo`. 단 `pruneDelivered` 는 가장 높은 항목은 전달돼도 남긴다 | [util.go:356](SmartBFT/internal/bft/util.go#L356)–[380](SmartBFT/internal/bft/util.go#L380). ViewData 를 만들 때 체크포인트 이하는 거른다([viewchanger.go:558](SmartBFT/internal/bft/viewchanger.go#L558)–[588](SmartBFT/internal/bft/viewchanger.go#L588)) |
| View 의 slot, 수신 큐 | View 인스턴스와 함께 사라짐. 새 인스턴스는 빈 창으로 시작 | [controller.go:421](SmartBFT/internal/bft/controller.go#L421)–[427](SmartBFT/internal/bft/controller.go#L427) |
| WAL 에서 복원한 slot | 첫 인스턴스에만 들어간다(`sync.Once`). 이후 인스턴스는 WAL 을 다시 읽지 않는다 | [util.go:465](SmartBFT/internal/bft/util.go#L465)–[470](SmartBFT/internal/bft/util.go#L470) |
| `MessageBacklog` | **지우지 않음.** 인스턴스들이 같은 객체를 공유한다. 다른 view 번호의 메시지가 처음 들어올 때 통째로 비워진다 | [util.go:457](SmartBFT/internal/bft/util.go#L457), [backlog.go:62](SmartBFT/internal/bft/backlog.go#L62)–[63](SmartBFT/internal/bft/backlog.go#L63) |
| WAL 레코드(버려진 접미사의 Proposed/Commit) | **지우지 않음.** view change 경로는 NewView 레코드를 쓰고([viewchanger.go:1348](SmartBFT/internal/bft/viewchanger.go#L1348)), sync 무결과 경로는 아무 레코드도 쓰지 않는다 | [controller.go:636](SmartBFT/internal/bft/controller.go#L636)–[649](SmartBFT/internal/bft/controller.go#L649) |
| view changer 의 표 모음(`viewChangeMsgs`, `viewDataMsgs`, `nvs`) | 지움 | [viewchanger.go:380](SmartBFT/internal/bft/viewchanger.go#L380)–[382](SmartBFT/internal/bft/viewchanger.go#L382), [456](SmartBFT/internal/bft/viewchanger.go#L456)–[457](SmartBFT/internal/bft/viewchanger.go#L457), [912](SmartBFT/internal/bft/viewchanger.go#L912), [1361](SmartBFT/internal/bft/viewchanger.go#L1361) |
| `committedDuringViewChange` | **초기화하는 코드가 없다.** 쓰기 한 곳([viewchanger.go:737](SmartBFT/internal/bft/viewchanger.go#L737)), 읽기 한 곳([viewchanger.go:546](SmartBFT/internal/bft/viewchanger.go#L546)–[547](SmartBFT/internal/bft/viewchanger.go#L547)) | 읽는 조건이 seq 일치라 영향은 좁아 보인다. 끝까지 따라가지는 않았다 — **미확인** |
| 요청 풀 예약 | 전부 해제 | [controller.go:430](SmartBFT/internal/bft/controller.go#L430) |
| 리더 토큰 | 중단 시 회수, 시작 시 `W − 복원 수` 만큼 발급 | [controller.go:513](SmartBFT/internal/bft/controller.go#L513), [controller.go:446](SmartBFT/internal/bft/controller.go#L446)–[457](SmartBFT/internal/bft/controller.go#L457) |
| barrier 표시 | 지움 | [controller.go:431](SmartBFT/internal/bft/controller.go#L431) |

정리되지 않은 상태가 다음 view 로 새는 경로는 네 가지다.

1. **새 low 자리의 옛 항목.** view 번호 비교 없이 다음 view change 에 그대로 보고된다. §17 (e) 의 정지를 만든다. 또 새 View 인스턴스는 이 항목을 모른다(WAL 복원은 한 번뿐이고 slot 은 비어 있다). 그래서 같은 seq 에 다른 pre-prepare 가 오면 받아들이고 `StoreProposalAt` 이 prepared 항목을 덮는다([util.go:269](SmartBFT/internal/bft/util.go#L269)–[278](SmartBFT/internal/bft/util.go#L278)). C2 다.
2. **`MessageBacklog` 재생이 지운 항목을 되살린다.** `changeView` 의 주석은 버려진 것이 "must not be reported as in flight again" 이라고 적는다([controller.go:488](SmartBFT/internal/bft/controller.go#L488)–[491](SmartBFT/internal/bft/controller.go#L491)). 같은 view 번호로 다시 뜬 팔로워는 첫 `doPhase` 에서 백로그를 읽어([view.go:523](SmartBFT/internal/bft/view.go#L523)–[538](SmartBFT/internal/bft/view.go#L538)) 같은 pre-prepare 와 prepare 를 다시 처리하고 항목을 다시 만든다. 주석이 말하는 불변식과 실제 동작이 반대다. 그리고 이 반대 동작이 C1 에서 팔로워를 구한다. 설계가 아니라 두 기능의 우연한 겹침이다. view 번호가 바뀐 뒤에는 `Messages` 가 번호 불일치로 빈 결과를 돌려주므로([backlog.go:107](SmartBFT/internal/bft/backlog.go#L107)) 옛 view 의 메시지가 새 view 로 새지는 않는다.
3. **메모리와 WAL 의 불일치.** sync 경로의 `clearAbove` 는 메모리만 지운다. 그 뒤 재시작하면 WAL 의 Proposed/Commit 레코드가 남아 있어 증거가 되살아날 수 있다. 재시작한 노드와 하지 않은 노드가 같은 이력에서 다른 ViewData 를 낸다. `Restore` 가 정확히 무엇을 되살리는지는 04 번 심사 영역이고 여기서는 따라가지 않았다 — **미확인**.
4. **in-flight view 의 commit 서명.** `commitInFlightProposal` 이 낸 서명은 `InFlightData` 에도 WAL 에도 남지 않는다. 정리할 것이 없다는 뜻이 아니라, 남겨야 할 것을 남기지 않는다는 뜻이다(C3).

`TestInFlightDataClearAboveAndEntries` ([util_test.go:568](SmartBFT/internal/bft/util_test.go#L568)) 는 `clearAbove` 의 map 동작만 본다. `TestInFlightClearedAfterSyncAndViewChange` 는 `InFlightData` 만 본다. 백로그, WAL, slot 과의 일관성을 함께 보는 테스트는 찾지 못했다.

---

## 19. 뒤처진 노드가 새 리더가 될 때 상태 전송과 view change 의 충돌

코드가 하는 일.

- **리더가 두 칸 이상 뒤처짐.** 앞선 노드의 ViewData 를 거절한다([viewchanger.go:672](SmartBFT/internal/bft/viewchanger.go#L672)–[675](SmartBFT/internal/bft/viewchanger.go#L675), 주석: "ignoring since the node might not have the right config"). 이 시점에 sync 를 부르지 않는다. 정족수를 못 모으니 NewView 가 나오지 않고, 모든 노드가 view change 타임아웃을 기다린 뒤 `Synchronizer.Sync()` + `StartViewChange` 로 다음 view 로 넘어간다([viewchanger.go:283](SmartBFT/internal/bft/viewchanger.go#L283)–[284](SmartBFT/internal/bft/viewchanger.go#L284)). 뒤처진 리더도 같은 타임아웃에서 sync 한다.
- **리더가 한 칸 뒤처짐.** ViewData 에 실린 last decision 의 서명 정족수를 확인하고 바로 전달한다([viewchanger.go:708](SmartBFT/internal/bft/viewchanger.go#L708)–[729](SmartBFT/internal/bft/viewchanger.go#L729)). ViewData 자체의 서명 확인은 그 뒤다([viewchanger.go:745](SmartBFT/internal/bft/viewchanger.go#L745)–[752](SmartBFT/internal/bft/viewchanger.go#L752)).
- **팔로워가 두 칸 이상 뒤처진 채 NewView 를 받음.** sync 를 부르고 그 NewView 는 처리하지 않는다([viewchanger.go:1170](SmartBFT/internal/bft/viewchanger.go#L1170)–[1172](SmartBFT/internal/bft/viewchanger.go#L1172)). 코드 주석이 미완성임을 적고 있다: "TODO check if I managed to sync to latest decision, revalidate new view, and join the other nodes". 이 노드는 sync 의 상태 응답(f+1 개 일치, [statecollector.go:124](SmartBFT/internal/bft/statecollector.go#L124))으로 새 view 번호를 알아내 NewView 레코드를 쓰고([controller.go:820](SmartBFT/internal/bft/controller.go#L820)–[833](SmartBFT/internal/bft/controller.go#L833)) view changer 에 알린다([controller.go:841](SmartBFT/internal/bft/controller.go#L841)–[844](SmartBFT/internal/bft/controller.go#L844)).
- **역행 방지.** `changeView` 는 더 낮은 view 번호를 무시하고([controller.go:467](SmartBFT/internal/bft/controller.go#L467)–[471](SmartBFT/internal/bft/controller.go#L471)), `informNewView` 는 현재보다 낮은 번호를 무시한다([viewchanger.go:369](SmartBFT/internal/bft/viewchanger.go#L369)–[372](SmartBFT/internal/bft/viewchanger.go#L372)).

충돌이 남는 곳.

1. **view changer 는 view v+1 로 넘어갔는데 컨트롤러는 view v 를 다시 띄운다.** view changer 의 `currView` 는 ViewChange 정족수에서 올라가고, 컨트롤러의 view 번호는 NewView 가 처리돼야 올라간다. 그 사이 타임아웃 → sync → `changeView(v, low, ·)` 가 실행되면 이미 ViewData 를 보낸 노드가 **떠난 view 를 빈 창으로 다시 돌린다.** 그 인스턴스는 prepare 와 commit 을 새로 낼 수 있다. P2, P3 위반이고 C1, C2 가 모두 이 경로를 탄다. upstream 의 "Do not start a view the node left again" (#766), "Don't move to a left view on a sync" (#808) 가 이 문제를 다루는 것으로 보인다(**미병합**, 제목만 확인).
2. **파이프라인에서는 "두 칸 뒤처진 다음 리더"가 흔해진다.** 문서와 코드 주석이 팔로워 f 명이 리더의 low 보다 두 번 이상 뒤처질 수 있다고 적는다([util.go:738](SmartBFT/internal/bft/util.go#L738)–[743](SmartBFT/internal/bft/util.go#L743)). 그 팔로워가 다음 리더이면 view change 한 번이 타임아웃 하나를 통째로 낭비한다. 리더 실패 시 복구 시간의 하한이 W=1 보다 나빠질 수 있다. 이 비용의 측정값은 내가 본 범위에 없다 — **미확인**.
3. **한 칸 앞선 last decision 의 즉시 전달**은 "서명 정족수가 있는 블록은 유일하다"를 가정한다. W>1 에서 이 가정이 깨질 수 있다("반례 후보" 절 4b).

테스트: `TestLaggingLeaderSyncsThenViewChanges` ([pipeline_viewchange_test.go:242](SmartBFT/test/pipeline_viewchange_test.go#L242)) 가 첫 항목을 본다. 노드 2 가 commit 을 못 받아 두 칸 뒤처지고, view 1 이 타임아웃되고, view 2 에서 합류한다. 전원 정직하고, 뒤처진 노드가 in-flight 를 든 채 떠난 view 를 다시 돌리는 상황(위 1)은 검사하지 않는다. `TestCatchingUpWithViewChange` ([basic_test.go:549](SmartBFT/test/basic_test.go#L549)), `TestLeaderCatchingUpAfterViewChange` ([basic_test.go:628](SmartBFT/test/basic_test.go#L628)) 는 W=1 베이스라인 테스트다.

---

## 20. 연속 view change, 분할, Byzantine 리더/노드에서의 안전성과 테스트 범위

| 시나리오 | 코드 읽기 판정 | 테스트 |
|---|---|---|
| 연속 view change, 전원 정직, 유실/지연만 | P1–P3 이 성립하는 한 slot 별 논증이 선다. sync 타임아웃이 끼면 C1 (옛 리더) | `TestRepeatedLeaderChangesKeepDecisions` ([pipeline_viewchange_test.go:203](SmartBFT/test/pipeline_viewchange_test.go#L203)), `TestMultiInFlightThenViewChange` (L151), `TestMultiInFlightThenLeaderDisconnect` (L177), `TestPipelineChainedViewChange` ([pipeline_chained_test.go:130](SmartBFT/test/pipeline_chained_test.go#L130)). 모두 최종 원장 일치만 확인 |
| 분할 후 복구 | 위와 같음 | W=1: `TestNodeViewChangeWhileInPartition`, `TestLeaderInPartition`, `TestAfterDecisionLeaderInPartition`, `TestLeaderInPartitionWithHealing`, `TestMultiLeadersPartition`, `TestNodePreparesTheRestInPartitionThenPartitionHeals` ([basic_test.go](SmartBFT/test/basic_test.go)). W>1 분할 테스트: `TestNodeOneSequenceBehindRejoins` ([view_split_test.go:378](SmartBFT/test/view_split_test.go#L378)), [pipeline_rejoin_test.go](SmartBFT/test/pipeline_rejoin_test.go) 의 둘 |
| 재시작이 낀 view change | 04 번 영역. 여기서는 판정하지 않음 | `TestPipelineRestartThenViewChangeCarriesRestored` (L283), `TestRestartDuringViewChangeReportsPrefix` (L311), `TestRestoreAfterViewChangeRecordKeepsPrefixInFlight` ([state_window_test.go:310](SmartBFT/internal/bft/state_window_test.go#L310)) |
| 남의 ViewData 위조 | 서명 검증이 막는다 | `TestNewViewWithForgedQuorum` ([viewchanger_test.go:2606](SmartBFT/internal/bft/viewchanger_test.go#L2606), W=1), `TestBadNewViewMessage` (L704), `TestBadViewDataMessage` (L481). 개별 케이스가 무엇을 덮는지는 일일이 대조하지 않았다 — **미확인** |
| 옛 view 의 ViewData 재사용 | `NextView != currView` 로 거절([viewchanger.go:601](SmartBFT/internal/bft/viewchanger.go#L601)–[604](SmartBFT/internal/bft/viewchanger.go#L604)) | 위 두 테스트에 해당 케이스가 있는지 **미확인** |
| Byzantine 노드가 **자기** ViewData 에 거짓 in-flight 를 실음 | prepared 거짓 신고 하나 + 정직 보유 f 명이면 A (§17 b). 이어서 **C3: 반례 가능성 있음** | 순수 함수 수준: `TestCheckInFlightPrefix` 의 "a byzantine node alone reports a prepared proposal" ([viewchanger_window_test.go:112](SmartBFT/internal/bft/viewchanger_window_test.go#L112)). 통합 수준 테스트 없음 |
| Byzantine 리더가 서로 다른 NewView 를 노드마다 보냄 | 자기 ViewData 를 두 벌 서명하면 한 묶음은 A, 다른 묶음은 B 가 된다(예: `{b: p✓, 1: p, 3: p}` 와 `{b: 없음, 1: p, 3: p}`). A 를 받은 쪽은 기록 없이 commit 서명을 낸다. C3 의 변형. 같은 view 에서 두 번째 NewView 를 받아들이는지는 **미확인**. 받아들이지 않아도 다음 view change 로 C3 과 같아진다 | 없음 |
| 창 안의 equivocation (같은 seq 에 다른 pre-prepare) | 인스턴스 안에서는 먼저 온 것만 받는다([view.go:651](SmartBFT/internal/bft/view.go#L651)). 한 digest 만 prepare 정족수를 얻는다. 인스턴스가 다시 뜨면 C2 | W=1: `TestLeaderModifiesPreprepare` 의 "conflicting proposals" ([basic_test.go](SmartBFT/test/basic_test.go)). **W>1 없음** |
| 선택적 전송(낮은 slot 의 prepare 를 막고 높은 slot 만 진행) | **반례 가능성 있음** ("반례 후보" 절) | `TestPipelineDecideInOrder` ([pipeline_window_test.go:251](SmartBFT/test/pipeline_window_test.go#L251)) 가 seq 1 의 commit 을 붙잡지만, view change 없이 순서대로 전달되는지만 본다. `prepareWithoutCommits` (L124–145) 는 전 slot 의 commit 을 막는다. **낮은 slot 만 막고 view change 를 거는 테스트 없음** |
| 옛 commit 인증서를 last decision 으로 제시 | **반례 가능성 있음** (4b) | 없음 |
| view change 타임아웃 → sync → 떠난 view 재시작 | C1, C2 | `TestInFlightClearedAfterSyncAndViewChange` 가 삭제 쪽을 기대값으로 고정. 안전성 쪽 테스트 없음 |
| barrier(재구성) 가 창에 있는 채 view change | 따라가지 않음 — **미확인** | `TestReconfigFlushesPipeline` ([pipeline_barrier_test.go:22](SmartBFT/test/pipeline_barrier_test.go#L22)), `TestViewChangeAfterReconfig` ([reconfig_test.go:614](SmartBFT/test/reconfig_test.go#L614), W=1). 둘을 겹친 테스트는 찾지 못함 |

요약: **Byzantine 행동을 W>1 로 넣는 통합 테스트는 하나도 없다.** 테스트 하네스는 `MutateSend`, 연결 끊기, 재시작으로 메시지를 떨어뜨리거나 붙잡는다. 거짓 ViewData 를 서명해 보내는 노드, 노드마다 다른 메시지를 보내는 리더, 옛 인증서를 다시 내는 노드는 표현하지 않는다. 논문이 "Byzantine 결함 하에서 안전"이라고 쓰려면 지금 가진 근거는 (i) 증명이 아닌 Lemma 다섯 줄과 (ii) crash 형 결함 테스트뿐이다.

---

## 반례 후보: commit 정족수를 가진 순번의 폐기

가설(W>1 에서만, n=4, f=1, 같은 view 의 slot s 와 s+1): s 는 pre-prepare 만 되고 s+1 은 commit 서명 2f+1 개를 얻는다. view change 가 s 를 버리면서 s+1 도 버린다. 새 view 에서 s 자리에 **같은 헤더**의 블록이 들어가면 옛 s+1 의 서명 묶음이 다시 유효한 체인이 된다.

**판정: 반례 가능성 있음.** 코드 읽기로 얻은 스케줄이고 실행으로 재현하지 않았다. 아래 (a)–(e) 가 근거다.

### (a) 정직 팔로워가 s 를 prepared 하기 전에 s+1 의 commit 을 보낼 수 있는가 — 있다

`stepWindow` 는 창을 낮은 seq 부터 돈다([view.go:555](SmartBFT/internal/bft/view.go#L555)–[600](SmartBFT/internal/bft/view.go#L600)). 다음 slot 으로 넘어가지 않는 조건은 셋뿐이다.

```go
if slot == nil { return }
if slot.phase == slotEmpty {
    if slot.prePrepare == nil { return } // a gap
    if seq != low && v.isBarrier(slot) { return }
    if !v.processProposal(slot) { return }
}
...
if v.isBarrier(slot) { return }
```

즉 **pre-prepare 가 없는 구멍, barrier, 잘못된 proposal** 이다. slot 이 `slotProposed` (prepare 정족수를 기다리는 중)에 머물러도 루프는 seq+1 로 넘어간다. s+1 이 prepare 를 `Quorum-1` 개 받으면 `stepPrepares` 가 서명을 만들고 Commit 레코드를 쓰고([view.go:918](SmartBFT/internal/bft/view.go#L918)) commit 을 방송한다([view.go:852](SmartBFT/internal/bft/view.go#L852)–[927](SmartBFT/internal/bft/view.go#L927)). 낮은 slot 의 상태를 보는 조건이 없다. 문서도 이것이 의도임을 적는다: "`prepared(k-1)` 까지 요구하면 파이프라인이 반쯤 직렬화되므로 그것은 요구하지 않는다" ([viewchange-trace.md:339](SmartBFT_Pipeline/docs/notes/viewchange-trace.md#L339)). 순서를 지키는 것은 전달(`tryDeliver`, [view.go:1304](SmartBFT/internal/bft/view.go#L1304))뿐이다.

같은 줄에서 문서는 이 상황이 "s 의 pre-prepare 가 유실된 경우로 좁혀진다"고 적는다. **틀렸다.** D2 는 pre-prepare 의 *처리*만 요구한다. s 의 pre-prepare 를 모두가 처리했고 prepare 만 모자란 상태에서 s+1 이 commit 정족수를 얻는 것을 막지 않는다.

### (b) 정직 노드의 ViewData 와 A1/A2/B 의 판정

정직 노드는 `[(s, p, prepared=false), (s+1, q, prepared=true)]` 를 보고한다(`getInFlightEntries`, [viewchanger.go:558](SmartBFT/internal/bft/viewchanger.go#L558)–[588](SmartBFT/internal/bft/viewchanger.go#L588)). `CheckInFlightPrefix` 는 s 부터 본다.

```go
if !present || !prepared { // nothing here, or not prepared, so no possible proposal
    noInFlightCount++
    continue
}
```

([viewchanger.go:1013](SmartBFT/internal/bft/viewchanger.go#L1013)–[1016](SmartBFT/internal/bft/viewchanger.go#L1016)). 세 보고가 모두 prepared 가 아니므로 후보가 없고(A1, A2 를 볼 대상이 없다) `noInFlightCount = 3 ≥ quorum` → B → `return true, prefix` ([viewchanger.go:1057](SmartBFT/internal/bft/viewchanger.go#L1057)–[1058](SmartBFT/internal/bft/viewchanger.go#L1058)). 접두사는 비어 있다. s+1 의 보고는 읽히지 않는다. 이어서 `ViewChanged(view, mySequence+1)` ([viewchanger.go:1362](SmartBFT/internal/bft/viewchanger.go#L1362)) → `changeView` → `clearAbove(s)` 가 `(s+1, q, prepared)` 를 지운다. **보고자가 전원 정직해도 이렇게 된다.** 단위 테스트가 이 판정을 기대값으로 둔다: "B in the middle: a lone node prepared beyond what the quorum saw; the prefix ends at 2 and its 3 and 4 are the discarded suffix (D1)" ([viewchanger_window_test.go:101](SmartBFT/internal/bft/viewchanger_window_test.go#L101)). 정족수가 위 slot 을 prepared 로 보고하는데 아래 slot 이 B 인 입력은 테스트 표에서 찾지 못했다.

### (c) 새 s 가 달라야 한다는 제약이나 서명을 view 에 묶는 장치 — 없다

- **블록 헤더는 view 와 무관하다.** Fabric 의 assembler 는 `(Number, PreviousHash, DataHash)` 로 헤더를 만든다([assembler.go:41](wt-fabric-pipeline/orderer/consensus/smartbft/assembler.go#L41)–[95](wt-fabric-pipeline/orderer/consensus/smartbft/assembler.go#L95)). view 번호가 든 consenter metadata 는 블록 metadata 에 들어가고 헤더에는 들어가지 않는다. 같은 높이에 같은 요청 묶음을 넣으면 view 가 달라도 헤더 해시가 같다.
- **서명이 덮는 범위.** `SignProposal` 은 `OrdererBlockMetadata(LastConfig, ConsenterMetadata) ‖ IdentifierHeader ‖ BlockHeader` 에 서명한다([signer.go:42](wt-fabric-pipeline/orderer/consensus/smartbft/signer.go#L42)–[66](wt-fabric-pipeline/orderer/consensus/smartbft/signer.go#L66)). 라이브러리가 넘기는 auxiliary 입력은 쓰지 않는다. 서명에 view metadata 가 들어가긴 한다. 그러나 그것은 서명 대상 데이터의 일부일 뿐이다.
- **검증자는 view 를 해석하지 않는다.** `BlockSignatureVerifier` 는 블록에 실린 metadata 바이트를 그대로 이어 붙여 서명 정책을 평가한다([blockutils.go:251](wt-fabric-pipeline/protoutil/blockutils.go#L251)–[300](wt-fabric-pipeline/protoutil/blockutils.go#L300)). `BlockVerificationAssistant.VerifyBlock` ([block_verification.go:243](wt-fabric-pipeline/common/deliverclient/block_verification.go#L243)–[272](wt-fabric-pipeline/common/deliverclient/block_verification.go#L272)) 과 `VerifyBlocksBFT` ([cluster/util.go:751](wt-fabric-pipeline/orderer/common/cluster/util.go#L751)–[785](wt-fabric-pipeline/orderer/common/cluster/util.go#L785)) 는 해시 체인, 데이터 해시, 서명 정책만 본다. "이 블록의 view 가 앞 블록의 view 이상인가" 같은 검사는 없다. 합의 경로의 `VerifyConsenterSig` 는 서명 안의 metadata 가 proposal 의 metadata 와 같은지만 본다([verifier.go:324](wt-fabric-pipeline/orderer/consensus/smartbft/verifier.go#L324)–[337](wt-fabric-pipeline/orderer/consensus/smartbft/verifier.go#L337)).
- **라이브러리 쪽.** `ValidateLastDecision` 은 `ViewId < NextView` 와 서명 정족수만 본다([viewchanger.go:769](SmartBFT/internal/bft/viewchanger.go#L769)–[816](SmartBFT/internal/bft/viewchanger.go#L816)). 이 decision 이 받는 쪽 원장의 마지막 블록과 같은 view 이력에 속하는지는 보지 않는다.
- 새 리더가 s 에 무엇을 제안해야 하는지에 대한 규칙도 없다. 정직한 새 리더도 풀에 남은 같은 요청으로 같은 배치를 만들면 같은 헤더를 낸다.

### (d) 어느 Lemma 가 이 경우를 배제하려 했고 무엇을 가정했는가

Lemma 4 + D1 이다. 문서는 이 상황을 알고 있다: "s 는 B(중단)인데 s+1 은 어떤 정직 노드가 이미 commit 정족수를 모아 둔 상황" ([viewchange-trace.md:333](SmartBFT_Pipeline/docs/notes/viewchange-trace.md#L333)). 그리고 안전성을 **전달 기준**으로 다시 정의해서 넘어간다: "s 없이 s+1 을 전달할 수 없으므로 … s+1 의 commit 인증서만으로는 전달이 일어나지 않는다" ([viewchange-trace.md:335](SmartBFT_Pipeline/docs/notes/viewchange-trace.md#L335)), "D1 로 그 이후의 인증서를 모두 파기" ([viewchange-trace.md:337](SmartBFT_Pipeline/docs/notes/viewchange-trace.md#L337), Lemma 4).

숨은 가정은 둘이다.

1. **"파기"가 전역적이다.** 실제로 지워지는 것은 정직 노드의 `InFlightData` 항목이다. 서명은 이미 방송됐다. Byzantine 노드 하나가 2f+1 개를 모아 둘 수 있고, 지울 방법이 없다.
2. **새 view 의 s 는 옛 s 와 헤더가 다르다.** 그래야 옛 s+1 이 체인에 붙지 않는다. 이 가정은 문서에 없고 코드에도 없다((c)).

"전달 기준 안전성"은 "한 높이에 정족수 서명 블록은 하나"보다 약한 성질이다. Fabric 에서 블록의 유효성은 후자로 정의된다. 피어와 동기화 중인 orderer 는 서명 묶음을 보고 블록을 받는다. 라이브러리 안에서도 `checkLastDecision` 이 같은 기준으로 전달한다. 그래서 약한 정의로 물러선 논증은 시스템이 실제로 기대는 성질을 덮지 못한다.

### (e) W=1 에서는 불가능한가 — 불가능하다

W=1 이면 창이 `[low, low+1)` 이고([view.go:557](SmartBFT/internal/bft/view.go#L557)) 위 seq 의 메시지는 한 칸까지만 받아 둔다(`acceptDepth`, [util.go:746](SmartBFT/internal/bft/util.go#L746)–[754](SmartBFT/internal/bft/util.go#L754)). 정직 노드는 s 를 **전달한 뒤에야** s+1 을 처리한다. 따라서 s+1 에 commit 인증서가 있으면 정직 노드 f+1 명 이상이 이미 s 를 전달했고, s 는 view change 의 대상이 아니다(base 아래). s+1 은 그 view change 에서 가장 낮은 slot 이고 §16 의 slot 별 논증이 그대로 적용된다(C3 는 별개 문제로 남는다). 인증서가 있는 slot 아래에 미결정 slot 이 있는 상태 자체가 W>1 이 새로 만든 것이다.

### 스케줄

노드 `[1=L, 2=b, 3=g, 4=h]`. b 만 Byzantine. 로테이션 없음, 리더 = `nodes[view % 4]`. W ≥ 2.

1. **view 0 (리더 L, 정직).** L 이 s 에 p, s+1 에 q 를 pre-prepare 한다(q 의 PreviousHash = p 의 헤더 해시). 전원이 둘 다 받아 처리한다. s 의 prepare 는 정직 노드 사이에서 지연되고 b 는 s 의 prepare 를 내지 않는다. s+1 의 prepare 는 전달된다. L, g, h 가 s+1 을 prepared 로 기록하고 commit 서명 σ_L, σ_g, σ_h 를 방송한다. 정직 노드끼리의 commit 은 지연되고 b 는 셋을 다 받는다. **b 가 q 의 완전한 서명 묶음을 가진다.** 아무도 아무것도 전달하지 않았다(s 가 막고 있다).
2. **view 1 로 변경 (리더 b).** L, g, h 의 ViewData 는 `[(s, p, 미prepared), (s+1, q, prepared)]`. s 에서 B. 접두사 없음. 전원 `clearAbove(s)` 로 q 를 지운다.
3. **view 1.** b 가 s 에 p 와 같은 요청 묶음으로 s′ 를 제안한다(헤더 해시 = p 의 헤더 해시, metadata 의 view 만 1). s+1 에는 q 와 다른 q′ 를 제안한다. L, h 가 s′, q′ 를 전달한다. g 는 s′ 를 전달했고 s+1 의 메시지는 지연된다.
4. 이제 높이 s+1 에 정족수 서명 블록이 둘 있다: q (view 0 의 σ_L, σ_g, σ_h) 와 q′ (view 1). 둘 다 PreviousHash 가 s′ 의 헤더 해시와 같다.
   - **4a. Fabric 수준.** b 가 q 를 피어나 동기화 중인 orderer 에 준다. 해시 체인, 데이터 해시, 서명 정책이 모두 통과한다((c)). 높이 s+1 에서 원장이 갈린다. orderer 의 BFT synchronizer 가 여러 출처를 어떻게 고르는지는 따라가지 않았다 — **미확인**. 피어가 한 orderer 에게서 받은 블록을 이 검증만으로 커밋하는지도 끝까지 따라가지 않았다 — **미확인**.
   - **4b. 라이브러리 수준(정직 orderer 사이의 전달 불일치).** b 가 침묵한다. 정직 노드들이 view 2 로 view change 를 시작한다(리더 = 노드 3 = g). g 는 ViewChange 를 두 개 받아 `currView = 2` 가 된다. b 가 ViewData 를 먼저 보낸다: `NextView = 2`, `last_decision = q` (view 0, seq s+1, 서명 셋). g 의 `mySequence = s` 이므로 "한 칸 앞" 분기다. `ValidateLastDecision` 이 통과하고([viewchanger.go:708](SmartBFT/internal/bft/viewchanger.go#L708)) `deliverDecision` 이 q 를 전달한다([viewchanger.go:729](SmartBFT/internal/bft/viewchanger.go#L729)). **g 는 q, L 과 h 는 q′ 를 s+1 에 전달했다.** 문서가 기준으로 삼은 전달 기준 안전성의 위반이다. 조건: g 가 L/h 의 ViewData 보다 b 의 것을 먼저 처리한다. 팔로워 쪽에도 같은 분기가 있다([viewchanger.go:1216](SmartBFT/internal/bft/viewchanger.go#L1216), [1237](SmartBFT/internal/bft/viewchanger.go#L1237)). 그 경로에서 전달이 NewView 전체 검증보다 먼저 일어나는지는 **미확인**.

**변형 (네트워크 지연 없이).** Byzantine 이 옛 리더인 경우다. b 가 리더로서 pre-prepare(s), pre-prepare(s+1) 을 g, h 에게만 보내고 넷째 노드 x 에게는 s 를 보내지 않는다. b 는 s 의 prepare 를 내지 않는다. g 는 s 에 대해 h 의 prepare 하나만 받아 prepared 가 못 된다. s+1 은 h 와 b 의 prepare 로 prepared 가 되고, g, h, b 의 commit 서명으로 인증서가 완성된다. view change 의 Q = {g, h, x} 는 전원 정직이고 s 에서 B 다. 이 변형에서 새 리더는 정직하므로 s′ 의 헤더가 p 와 같아지는 것은 새 리더의 배치가 p 와 같을 때다. b 는 p 를 정할 때 다음 리더가 만들 배치를 맞히면 된다. 맞힐 수 있는 조건(풀 순서, 배치 한도)은 따라가지 않았다 — **미확인**.

### 닫는 규칙 (추론일 뿐이다. 구현되지 않았고 검증되지 않았다)

**R1: 노드는 창에서 자기보다 낮은 모든 slot 이 로컬에서 prepared(또는 전달됨)일 때만 slot k 의 commit 서명을 낸다.**

view change 정족수 교차에서 충분한지 따져 본다. n = 3f+1 로 둔다.
- k 에 인증서가 있으면 정직 서명자가 f+1 명 이상이다. R1 에 의해 이들은 모든 j ≤ k 에 대해 j 를 전달했거나 `(j, v_j, prepared)` 를 들고 있다.
- ViewData 집합 Q (|Q| ≥ 2f+1) 밖의 노드는 n − |Q| 명이므로 Q 안의 정직 서명자는 |Q| − 2f 명 이상이다. 그러면 j 에서 `noInFlightCount ≤ 2f < quorum` 이라 B 가 성립하지 않는다.
- 다른 값 p′ 는 `noArgument ≤ 2f < quorum` 이라 A1 을 통과하지 못한다.
- 따라서 모든 j ≤ k 에서 v_j 가 유지되거나 `ok=false` 로 멈춘다. k 아래에서 접두사가 끊기지 않으므로 인증서가 있는 slot 이 버려지지 않는다.

한계.
- R1 은 P1–P3 위에 선다. C1–C4 가 열려 있으면 R1 을 넣어도 같은 방식으로 깨진다.
- 안전성만 준다. 유지되려면 A2(보유 f+1)가 성립해야 하고, |Q| 가 정확히 정족수이면 Q 안의 정직 서명자가 한 명일 수 있어 ViewData 를 더 기다려야 한다. 라이브니스 논증이 따로 필요하다.
- prepare 단계의 겹침은 남지만 commit 이 순서대로 나가므로 지연이 큰 slot 하나가 뒤 slot 의 commit 을 막는다. 처리량 비용은 측정된 바 없다. 문서가 `prepared(k-1)` 요구를 "반쯤 직렬화"라며 기각한 것과 같은 종류의 비용이다.

검토했으나 충분하지 않다고 본 대안.
- **R2: prepared slot 아래의 slot 은 무조건 들고 간다.** 아래 slot 의 값을 정하려면 A2(보유 f+1)가 필요한데, |Q| = 2f+1 일 때 Q 안의 정직 서명자는 한 명까지 줄 수 있다. in-flight 보고는 서명된 증거가 아니므로 정직 한 명의 보고와 Byzantine 한 명의 거짓 보고를 구별할 수 없다. SmartBFT 의 prepare 는 서명이 없어서 prepare 인증서를 ViewData 에 실을 수도 없다. 메시지 형식을 바꾸지 않고는 안 된다.
- **R3: 검증자가 view 단조성을 확인하거나 헤더에 view 를 넣는다.** Fabric 블록 헤더 형식과 모든 검증자(피어 포함)를 바꿔야 한다. 라이브러리 수준의 변경으로 끝나지 않는다.

---

## 불변식 목록

"테스트"는 그 불변식을 직접 겨냥한 테스트가 있다는 뜻이고 증명이 아니다. "문서"는 논증이 글로 적혀 있다는 뜻이다.

| # | 불변식 | 강제 위치 | 테스트 | 문서 | 비고 |
|---|---|---|---|---|---|
| I1 | 전달은 seq 순서대로, 빈칸 없이 | [view.go:1304](SmartBFT/internal/bft/view.go#L1304), [viewchanger.go:1320](SmartBFT/internal/bft/viewchanger.go#L1320)–[1331](SmartBFT/internal/bft/viewchanger.go#L1331) | `TestPipelineDecideInOrder` | Lemma 2 | sync 는 애플리케이션 책임 |
| I2 | slot 은 `[low, low+W)` 안에서만 처리된다 | [view.go:557](SmartBFT/internal/bft/view.go#L557) | `TestPipelineLeaderStopsAtWindow`, `TestPipelineFollowerBehindKeepsUp` | 코드 주석 | P4 의 근거 |
| I3 | D2: k 의 prepare 전에 low..k−1 의 pre-prepare 를 처리 | `stepWindow` 의 gap 반환 | 직접 겨냥한 테스트는 찾지 못함 | D2 | prepared 는 요구하지 않음 |
| I4 | (view, seq) 당 pre-prepare 하나 | [view.go:651](SmartBFT/internal/bft/view.go#L651) — **인스턴스 단위** | W=1: `TestLeaderModifiesPreprepare` | "Lemma 초안 4" 인용 | view 번호 단위로는 강제 안 됨 (C2) |
| I5 | commit 서명 전에 prepared 증거 기록 (P1) | 정상 경로 [view.go:918](SmartBFT/internal/bft/view.go#L918) | 없음 | S1 이 가정 | `commitInFlightProposal` 에서 위반 (C3) |
| I6 | prepared 증거는 전달 전까지 유지 (P2) | **없음** | 반대 동작을 고정하는 테스트가 있음 | 반대로 적혀 있음("삭제가 맞음") | C1, C2 |
| I7 | ViewData 를 낸 뒤 옛 view 의 서명을 새로 내지 않음 (P3) | **없음** | 없음 | 없음 | C4, §19-1 |
| I8 | ViewData 가 commit 서명한 미전달 slot 을 모두 덮음 (P4) | [viewchanger.go:558](SmartBFT/internal/bft/viewchanger.go#L558)–[588](SmartBFT/internal/bft/viewchanger.go#L588) + I2 | `TestPrepareViewDataMultiInFlight` | 부분적 | 성립 |
| I9 | ViewData 의 in-flight 목록은 연속이고 W 이하 | [viewchanger.go:823](SmartBFT/internal/bft/viewchanger.go#L823)–[856](SmartBFT/internal/bft/viewchanger.go#L856) | `TestValidateInFlightEntries` | 설계 문서 | |
| I10 | 같은 ViewData 집합이면 리더와 팔로워가 같은 접두사를 계산 | `CheckInFlightPrefix` | 표 테스트(f=1, quorum=3 고정, [viewchanger_window_test.go:54](SmartBFT/internal/bft/viewchanger_window_test.go#L54)) | 없음 | n=3f+3 에서 map 순서 의존 |
| I11 | D1: 새 view 는 low 위가 빈 채로 시작 | [controller.go:492](SmartBFT/internal/bft/controller.go#L492) | `TestInFlightDataClearAboveAndEntries`, `TestInFlightClearedAfterSyncAndViewChange` | D1 | 백로그 재생이 되살림 (§18-2) |
| I12 | 한 높이에 체인으로 이어지는 정족수 서명 블록은 하나 | **없음** | 없음 | 없음(전달 기준으로 후퇴) | "반례 후보" 절 |
| I13 | ViewData/NewView 의 last decision 은 서명 정족수를 갖고 `ViewId < NextView` | [viewchanger.go:769](SmartBFT/internal/bft/viewchanger.go#L769)–[816](SmartBFT/internal/bft/viewchanger.go#L816) | `TestBadViewDataMessage`, `TestBadNewViewMessage` | 없음 | I12 를 가정 |
| I14 | W>1 이면 리더 로테이션 off | [config.go:217](SmartBFT/pkg/types/config.go#L217)–[218](SmartBFT/pkg/types/config.go#L218) | [pipeline_config_test.go](SmartBFT/test/pipeline_config_test.go) (케이스 이름 **미확인**) | 설계 문서 | |
| I15 | 리더 토큰 + in-flight + 복원 수 = W | [controller.go:446](SmartBFT/internal/bft/controller.go#L446)–[457](SmartBFT/internal/bft/controller.go#L457) | `TestControllerTokenSemaphore`, `TestControllerTokensAfterRestore` | R1/R3 주석 | view change 뒤 발급 |

안전성 논증이 기대는 I5, I6, I7, I12 넷이 **강제도, 테스트도, 문서의 논증도 없는** 칸이다.

---

## 증명의 빈틈

저널 수준의 논증이 되려면 아래가 필요하다. 지금은 하나도 없다.

1. **합의(agreement) 정리.** "두 정직 노드가 같은 seq 에 다른 값을 전달하지 않는다"를 **모든 view, 창의 모든 slot** 에 대해. 필요한 보조정리:
   - (view 내) 한 view 번호에서 한 seq 에 commit 정족수를 얻는 값은 하나다. 인스턴스 재시작(C2)을 다루는 조건이 들어가야 한다.
   - (증거 지속) commit 서명을 낸 정직 노드는 그 slot 이 전달되거나 정족수 판정으로 버려질 때까지 prepared 증거를 보고한다. 정상 경로, in-flight view 경로, sync 경로, 재시작 경로 각각에 대해.
   - (view 간 귀납) view v 에서 slot s 에 v 값의 인증서가 생겼으면 모든 v′ > v 에서 s 에 다른 값의 pre-prepare 가 정직 노드에게 받아들여지지 않는다. PBFT 증명의 중심인데 문서에는 "Lemma 2–4 로부터" 한 줄이다.
   - (창) 위 귀납이 slot 마다 독립으로 서는지, 아니면 아래 slot 에 의존하는지. 지금 코드는 의존한다(아래가 B 이면 위를 버린다). 그러면 "인증서가 있는 slot 아래는 모두 유지된다"는 보조정리가 필요하고, 현재 규칙으로는 거짓이다.
2. **인증서 수준의 유일성.** 전달 기준이 아니라 "체인으로 이어지는 정족수 서명 블록은 높이마다 하나". Fabric 의 블록 검증과 `checkLastDecision` 이 이 성질을 쓴다.
3. **유효성(validity).** 전달된 블록은 리더가 제안했고 정직 노드가 검증한 것이다. A2 가 "정직 보유자 한 명 이상"을 주는 것이 근거인데 n=3f+1 가정과 함께 적혀야 한다. 창 안의 체인 검증(k+1 이 k 를 참조)이 view change 뒤 접두사 commit 경로에서도 유지되는지도 포함해야 한다 — 이 부분은 **미확인**.
4. **라이브니스.** 부분 동기에서 정직 리더의 view 가 결국 진행한다는 논증. 문서는 "별도(열린 문제 1·3)"라고만 적었다. 구체적으로 막히는 곳: §17 (e) 의 `ok=false` 반복, §19-2 의 뒤처진 리더, Byzantine 한 명의 거짓 prepared 보고로 인한 지연(§17 a′), 로테이션을 끈 데 따른 영향.
5. **재구성 barrier 와의 상호작용.** barrier 가 창에 있을 때 view change 가 나면 접두사 규칙이 barrier 앞뒤를 어떻게 다루는지, 구성(n, f, quorum)이 바뀌는 seq 를 가로지르는 접두사에 어느 정족수가 적용되는지. 따라가지 않았다 — **미확인**. 문서에서 이에 대한 Lemma 를 찾지 못했다.
6. **WAL 복원과의 상호작용.** 재시작한 노드의 ViewData 가 재시작하지 않은 노드의 것과 같은 증거를 싣는다는 보조정리. §18-3 의 불일치가 반례 방향이다. 상세는 04 번 문서.
7. **n ≠ 3f+1.** 코드는 임의의 n 을 받는다. 논증은 3f+1 만 센다. n=3f+3 에서 A 의 유일성이 깨진다.

**기계 검증.** 저장소 전체(깊이 6 까지)에서 `*.tla`, `*.ivy`, `*.v`, `*.thy`, `*.als`, `*.pml` 을 찾았고 **하나도 없다.** TLA+ 모델, Ivy 증명, Coq/Isabelle 증명, 모델 검사 결과 모두 **존재하지 않는다.** 문서가 말하는 "기계적으로 확인"은 11 개 입력의 표 테스트다.

---

## 심사자 관점의 지적

1. **핵심 안전성 주장에 증명이 없다.** Lemma 다섯 개 중 둘은 적힌 대로는 거짓이고(Lemma 1, Lemma 5), 하나는 결론이 틀렸고(Lemma 3), 정리는 한 문장이다. view 간 귀납이 없다. 문서가 "증명"이나 "기계적 확인"이라고 부르는 것은 단위 테스트다. 이 상태로 "safety is preserved"라고 쓰면 심사에서 바로 막힌다.

2. **파이프라인이 새로 만든 안전성 구멍이 있다(반례 가능성 있음).** 낮은 slot 이 prepared 가 아니어도 높은 slot 의 commit 서명이 나가고, view change 는 낮은 slot 과 함께 그 인증서를 버린다. 버려진 인증서는 Byzantine 노드 손에 남고, 새 s 가 같은 헤더이면 다시 유효해진다. 라이브러리 안에서는 `checkLastDecision` 을 통해 정직 노드가 그것을 전달할 수 있다. 문서는 이 상황을 알면서 안전성 정의를 "전달 기준"으로 낮춰 넘어갔다. W=1 에서는 생기지 않는다. 논문의 기여 자체가 이 구멍을 만든다.

3. **물려받은 view change 가 이미 깨져 있을 수 있다(C3, 반례 가능성 있음).** in-flight view 가 낸 commit 서명이 어디에도 기록되지 않아, 같은 노드가 다음 view change 에서 "prepared 아님"이라고 보고한다. n=4, Byzantine 한 명으로 같은 seq 에 다른 블록이 전달되는 스케줄이 나온다. upstream 은 이 경로를 다시 설계했고 이 fork 는 병합하지 않았다. "기반 프로토콜의 안전성은 주어진 것"이라는 전제를 논문이 쓸 수 없다.

4. **`clearAbove` 를 모든 view 시작 경로에 건 것은 설계 오류로 보인다(C1).** 정족수 판정 없이 sync 타임아웃만으로 commit 서명한 slot 의 증거를 지운다. 문서는 이를 "맞다"고 적었고 테스트가 기대값으로 고정했다. 팔로워가 살아남는 것은 `MessageBacklog` 재생이 지운 것을 되살리기 때문이고, 이 의존은 어디에도 적혀 있지 않다. 주석이 말하는 불변식("다시 보고되면 안 된다")과 실제 동작이 반대다.

5. **Byzantine 결함을 넣은 테스트가 W>1 에 없다.** 전부 정직 노드 + 유실/지연/재시작이다. 위 2–4 의 스케줄은 어느 테스트에도 걸리지 않는다. "테스트 N 개 통과"는 crash 결함에서 원장이 일치했다는 뜻 이상이 아니다.

6. **view 번호를 쓰지 않는 판정식.** in-flight 항목끼리 view 를 비교하지 않는다. 옛 view 의 prepared 잔재 하나가 정직 노드 셋만으로 view change 를 `ok=false` 에 묶는다(§17 e). 라이브니스 논증이 없으므로 이것이 영구 정지인지조차 문서로 답할 수 없다.

7. **가정이 적혀 있지 않다.** n=3f+1, 로테이션 off, 모든 노드 같은 depth, sync 의 정직성, 헤더 체이닝, "먼저 온 pre-prepare 가 이긴다"의 범위. n=3f+3 에서 접두사 계산이 Go map 순회 순서에 따라 달라지는 것은 가정을 적었다면 드러났을 문제다. 로테이션을 끄면서 잃는 성질(리더 검열 저항)도 논문에 비용으로 적어야 한다.

8. **파이프라인이 view change 의 흔한 경로를 느리게 만든다.** 팔로워가 두 칸 이상 뒤처지는 것이 정상 동작이 됐고, 그런 노드가 다음 리더이면 view change 타임아웃 하나를 통째로 쓴다. 두 칸 뒤처진 팔로워의 NewView 처리는 코드에 TODO 로 남아 있다. 리더 실패 시 복구 시간을 W 별로 잰 결과가 없으면 파이프라인의 이득을 정상 경로 처리량만으로 주장하게 된다.

**이 문서의 한계.** 모든 반례 후보는 코드를 읽어 구성한 스케줄이다. 빌드와 테스트를 돌리지 않았으므로 **재현된 것은 하나도 없다.** 논문에 쓰기 전에 C3, C1, "commit 정족수를 가진 순번의 폐기" 세 스케줄을 테스트 하네스에 Byzantine 노드를 넣어 재현하거나, 막는 코드 경로를 찾아 반박해야 한다. 작은 모델(n=4, W=2, view 3 개)의 TLA+ 모델 검사가 가장 싼 확인 방법이다.
