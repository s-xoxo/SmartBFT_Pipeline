# 02. 파이프라인 알고리즘의 신규성과 선행 연구 (질문 7–12, 44)

- 작성일: 2026-12-04. 대상: `SmartBFT` main `69c93043`, 대조군 `wt-baseline` `32a628d6`, Fabric 포크 `wt-fabric-pipeline` `523f5eee5b`.
- 관점: SCIE 저널 심사자. 옹호가 아니라 반박을 먼저 적는다.
- 코드·문서는 읽기만 했다. 빌드, 테스트, 벤치는 돌리지 않았다. 이 문서의 성능 수치는 전부 `docs/progress.md` 와 `results/` 에 이미 적힌 값이고 새로 잰 것은 없다.
- 코드 링크는 `/Users/liam/Desktop/smartbft` 기준 상대 경로다.

## 0. 근거 표기와 출처

선행 연구에 대한 서술은 아래 출처를 실제로 열어 확인한 범위로 제한했다. 확인 수준을 세 단계로 표시한다.

- **[본문]** 논문 본문(HTML 판)을 열어 해당 절을 확인했다.
- **[초록]** 초록 또는 서지 정보만 확인했다. 세부 메커니즘은 주장하지 않는다.
- **미확인** 열지 못했거나 해당 내용을 찾지 못했다. 기억에 의존한 서술은 넣지 않았다.

| 약칭 | 서지 | 확인 수준 |
|---|---|---|
| PBFT99 | Castro, Liskov. "Practical Byzantine Fault Tolerance". OSDI 1999, pp. 173–186. <https://www.usenix.org/legacy/events/osdi99/full_papers/castro/castro_html/node4.html> | [본문] §4.2–4.4 |
| PBFT02 | Castro, Liskov. "Practical Byzantine Fault Tolerance and Proactive Recovery". ACM TOCS 20(4):398–461, 2002. <https://pmg.csail.mit.edu/bft/castro02practical-abstract.html> | [초록] 서지만. 본문 PDF 는 텍스트로 읽지 못했다 |
| Chondros11 | Chondros, Kokordelis, Roussopoulos. "On the Practicality of 'Practical' Byzantine Fault Tolerance". arXiv:1110.4854. <https://arxiv.org/abs/1110.4854> | [본문] §2.1 (PBFT 구현의 배칭과 congestion window 를 서술한 2차 출처) |
| SmartBFT21 | Barger, Manevich, Meir, Tock. "A Byzantine Fault-Tolerant Consensus Library for Hyperledger Fabric". ICBC 2021. arXiv:2107.06922. <https://arxiv.org/abs/2107.06922> | [본문] §II–VII |
| Mir | Stathakopoulou, David, Pavlovic, Vukolić. "Mir-BFT: High-Throughput Robust BFT for Decentralized Networks". arXiv:1906.05552. <https://arxiv.org/abs/1906.05552> | [본문]. 저널 게재 정보는 arXiv 페이지에 없어 미확인 |
| ISS | Stathakopoulou, Pavlovic, Vukolić. "State-Machine Replication Scalability Made Simple". arXiv:2203.05681. <https://arxiv.org/abs/2203.05681> | [초록]. 게재 학회는 arXiv 페이지에 없어 미확인 |
| HotStuff | Yin, Malkhi, Reiter, Gueta, Abraham. "HotStuff: BFT Consensus in the Lens of Blockchain". arXiv:1803.05069 (PODC 2019 논문의 확장판). <https://arxiv.org/abs/1803.05069> | [본문] |
| Kauri-pre | Neiheiser, Matos, Rodrigues. "The quest for scaling BFT Consensus through Tree-Based Vote Aggregation". arXiv:2103.12112. <https://arxiv.org/abs/2103.12112> | [본문]. 본문은 시스템을 "Our-System" 이라 부르고 Kauri 라는 이름을 쓰지 않는다. 같은 저자의 선행 원고로 판단하지만 동일성은 페이지에서 확인되지 않는다 |
| Kauri | Neiheiser, Matos, Rodrigues. "Kauri: Scalable BFT Consensus with Pipelined Tree-Based Dissemination and Aggregation". SOSP 2021. 저널판 "Kauri: BFT consensus with pipelined tree-based dissemination and aggregation", ACM TOCS 2026, DOI 10.1145/3769423 (기관 저장소 <https://research-explorer.ista.ac.at/record/21017> 는 열람 시 503 오류) | [초록] 검색 결과에 실린 초록 인용만. SOSP 판과 TOCS 판 본문은 미확인 |
| RDB | Gupta, Rahnama, Sadoghi. "Permissioned Blockchain Through the Looking Glass: Architectural and Implementation Lessons Learned". arXiv:1911.09208. <https://arxiv.org/abs/1911.09208> | [본문] §II-B, §IV-E, §IV-F. 게재 학회는 미확인 |
| RCC | Gupta, Hellings, Sadoghi. "RCC: Resilient Concurrent Consensus for High-Throughput Secure Transaction Processing". ICDE 2021. arXiv:1911.00837. <https://arxiv.org/abs/1911.00837> | [초록] |
| SBFT | Golan Gueta 외. "SBFT: a Scalable and Decentralized Trust Infrastructure". arXiv:1804.01626. <https://arxiv.org/abs/1804.01626> | [초록]. 게재 학회 미확인 |
| Narwhal | Danezis, Kokoris-Kogias, Sonnino, Spiegelman. "Narwhal and Tusk: A DAG-based Mempool and Efficient BFT Consensus". arXiv:2105.11827. <https://arxiv.org/abs/2105.11827> | [초록]. 게재 학회 미확인 |
| Bullshark | Spiegelman, Giridharan, Sonnino, Kokoris-Kogias. "Bullshark: DAG BFT Protocols Made Practical". arXiv:2201.05677. <https://arxiv.org/abs/2201.05677> | [초록]. 게재 학회 미확인 |
| SS12/SS13 | Santos, Schiper. "Tuning Paxos for high-throughput with batching and pipelining". ICDCN 2012 (<https://infoscience.epfl.ch/record/169647>). 저널판 "Optimizing Paxos with batching and pipelining". Theoretical Computer Science, 2013 (<https://infoscience.epfl.ch/record/189440>) | [초록] 초록과 검색 결과가 인용한 본문 한 문장 |
| FH06 | Friedman, Hadad. "Adaptive Batching for Replicated Servers". SRDS 2006, pp. 311–320. DOI 10.1109/SRDS.2006.8 | [초록] |
| deSa13 | de Sá, Freitas, Macêdo. "Adaptive Request Batching for Byzantine Replication". ACM SIGOPS Operating Systems Review 47(1):35–42, 2013. DOI 10.1145/2433140.2433149 | [초록] |
| SBRC26 | "Adaptive Block Size and Block Timeout for Hyperledger Fabric Networks". SBRC 2026. <https://sol.sbc.org.br/index.php/sbrc/article/download/42275/42042/> | [초록] 검색 결과 요약만. 저자명 미확인 |
| CJ89 | Chiu, Jain. "Analysis of the increase and decrease algorithms for congestion avoidance in computer networks". Computer Networks and ISDN Systems 17(1):1–14, 1989 | [초록] |
| etcd-raft | `go.etcd.io/raft/v3` 문서의 `MaxInflightMsgs`, `tracker.Inflights`. <https://pkg.go.dev/go.etcd.io/raft/v3>, <https://pkg.go.dev/go.etcd.io/raft/v3/tracker> | 문서 인용(검색 결과) |
| BFT-SMaRt | Bessani, Sousa, Alchieri. "State Machine Replication for the Masses with BFT-SMaRt". DSN 2014 | **미확인**. 본문을 열지 못했다. 이 문서에서 BFT-SMaRt 에 대해 쓰는 내용은 SmartBFT21 이 그 프로토콜에 대해 말한 것뿐이다 |

---

## 7. PBFT 의 low/high watermark 창 안 동시 인스턴스와 무엇이 다른가

### 7.1 결론부터

핵심 구조는 PBFT 와 같다. 한 뷰, 한 primary 아래에서 창 안의 여러 순번이 각자 3단계를 독립적으로 진행하고, 커밋은 순서가 어긋날 수 있으며, 실행(전달)만 순서를 지킨다. 뷰 체인지가 순번별 prepared 증거를 모아 새 뷰로 넘기는 것도 같다. 이 프로젝트의 코드 주석과 결정 노트가 스스로 그렇게 적고 있다.

- [util.go:736](SmartBFT/internal/bft/util.go#L736) `storedWindows` 주석: "Keeping them, as PBFT keeps the messages up to its high watermark".
- [decisions-2026-11-04.md:134](SmartBFT_Pipeline/docs/notes/decisions-2026-11-04.md#L134): "`fix/follower-window` 승인 — PBFT 워터마크 방식".
- [design-pipeline-window.md:785](SmartBFT_Pipeline/docs/notes/design-pipeline-window.md#L785): "결정(PBFT 워터마크 방식)".

다른 점은 있다. 다만 그 차이는 새 합의 아이디어에서 나온 것이 아니라 두 가지 제약에서 나왔다. (1) Fabric 블록은 직전 블록 헤더의 해시를 제안 안에 담는다. (2) SmartBFT 의 commit 메시지 서명이 곧 Fabric 블록 서명이다. 그리고 그 차이 중 가장 중요한 하나(접미사 폐기)는 PBFT 가 지키던 불변식을 약하게 만든다. 심사자는 이것을 "신규성" 보다 먼저 "위험" 으로 읽는다.

### 7.2 같은 것

| 항목 | PBFT (PBFT99) | 이 구현 |
|---|---|---|
| 창 안 동시 진행 | §4.2: pre-prepare 는 순번이 "between a low water mark, h, and a high water mark, H" 일 때만 수락 | 처리 창 `[low, low+W)`, 보관 창 `[low+W, low+A]` (A=4W). 라우팅 [view.go:419](SmartBFT/internal/bft/view.go#L419)–[441](SmartBFT/internal/bft/view.go#L441), 상수 [util.go:744](SmartBFT/internal/bft/util.go#L744) |
| 순번별 독립 3단계 | pre-prepare, prepare, commit 을 순번마다 수행 | 슬롯별 `seqState` ([view.go:191](SmartBFT/internal/bft/view.go#L191)), `stepPrepares` [view.go:852](SmartBFT/internal/bft/view.go#L852), `stepCommits` [view.go:931](SmartBFT/internal/bft/view.go#L931) |
| 비순차 커밋, 순차 실행 | §4.2: "it is possible for a replica to commit requests out of order". 실행은 더 낮은 순번이 모두 실행된 뒤 | 슬롯은 각자 `slotCommitted` 까지 가고, 전달은 `slots[ProposalSequence]` 가 committed 일 때만 ([view.go:1304](SmartBFT/internal/bft/view.go#L1304)–[1323](SmartBFT/internal/bft/view.go#L1323)) |
| 한 순번에 pre-prepare 하나 | 수락 조건의 정확한 문구는 이번 확인에서 인용을 남기지 못했다 (미확인). baseline SmartBFT 는 용량 1 채널이 차 있으면 뒤에 온 pre-prepare 를 버린다 ([view.go:322](wt-baseline/internal/bft/view.go#L322)–[326](wt-baseline/internal/bft/view.go#L326)) | "the first one wins" [view.go:651](SmartBFT/internal/bft/view.go#L651)–[665](SmartBFT/internal/bft/view.go#L665) |
| 뷰 체인지가 순번별 증거 집합을 운반 | §4.4: VIEW-CHANGE 의 P 는 안정 체크포인트 이후 prepared 된 요청마다의 P_m | `ViewData.in_flight` 반복 필드 ([messages.proto:80](SmartBFT/smartbftprotos/messages.proto#L80)), 생성 [viewchanger.go:558](SmartBFT/internal/bft/viewchanger.go#L558) |
| 리더의 동시 제안 수 상한 | 창 크기 k (H = h + k) | 용량 W 채널을 세마포어로 사용 ([controller.go:1064](SmartBFT/internal/bft/controller.go#L1064), R1 [controller.go:446](SmartBFT/internal/bft/controller.go#L446)–[459](SmartBFT/internal/bft/controller.go#L459), R2 [controller.go:721](SmartBFT/internal/bft/controller.go#L721)) |

PBFT 구현의 primary 가 "수신했지만 아직 실행하지 않은 요청 수" 가 congestion window 를 넘으면 pre-prepare 발행을 미루고, 발행할 때는 밀린 요청을 가능한 한 많이 한 pre-prepare 에 담는다는 점도 2차 출처(Chondros11 §2.1)로 확인된다. 이것은 리더 토큰 세마포어와 "부하가 오르면 배치가 커진다" 는 동작의 직접 선행 기술이다. 1차 출처(PBFT02 의 request batching 절)의 정확한 규칙은 **미확인**이다. 저자가 원문을 직접 확인해 인용해야 한다.

### 7.3 다른 것

| # | 차이 | PBFT | 이 구현 | 원인 | 평가 |
|---|---|---|---|---|---|
| a | low watermark 의 정의 | h = 마지막 안정 체크포인트의 순번 (§4.3) | low = 전달하지 않은 가장 낮은 순번. 전달마다 1 씩 전진 ([view.go:1327](SmartBFT/internal/bft/view.go#L1327)) | SmartBFT 에는 PBFT 식 체크포인트 프로토콜이 없고, 전달된 블록 자체가 서명된 증거다 | 단순화. 신규성 없음 |
| b | **접두사 규칙(D2)** | pre-prepare 수락에 순번 간 순서 조건이 없다 | 슬롯 k 의 pre-prepare 는 창 안의 더 낮은 슬롯이 모두 처리된 뒤에만 검증·기록·prepare 된다 ([view.go:500](SmartBFT/internal/bft/view.go#L500)–[503](SmartBFT/internal/bft/view.go#L503) 주석, 중단 지점 [view.go:563](SmartBFT/internal/bft/view.go#L563)–[565](SmartBFT/internal/bft/view.go#L565)) | 제안 k 가 제안 k−1 의 헤더 해시를 담으므로 검증에 직전 제안이 필요하다 ([view.go:976](SmartBFT/internal/bft/view.go#L976), Fabric 쪽 [verifier.go:112](wt-fabric-pipeline/orderer/consensus/smartbft/verifier.go#L112)–[127](wt-fabric-pipeline/orderer/consensus/smartbft/verifier.go#L127)) | 체인 제약에 따른 적응. 제한적 신규성 |
| c | **뷰 체인지의 빈 순번 처리** | 새 primary 가 min-s..max-s 의 모든 순번에 pre-prepare 를 다시 내고, P 에 없는 순번은 null request 로 채운다 ("its execution is a no-op", §4.4). prepared 된 순번은 하나도 버리지 않는다 | B 조건이 처음 성립하는 순번에서 멈추고 그 위를 전부 버린다. commit 정족수가 완성된 순번도 버린다 ([viewchanger.go:1057](SmartBFT/internal/bft/viewchanger.go#L1057)–[1058](SmartBFT/internal/bft/viewchanger.go#L1058), 파기 [controller.go:492](SmartBFT/internal/bft/controller.go#L492), [util.go:335](SmartBFT/internal/bft/util.go#L335)) | 블록 번호와 해시 체인 때문에 null 블록으로 구멍을 메울 수 없다 | 실질적 차이. 동시에 가장 큰 위험 지점 (7.4) |
| d | 넘겨받은 제안의 마무리 | 새 뷰에서 pre-prepare 부터 다시 수행 | 새 뷰를 시작하기 전에 접두사를 `commitInFlightProposal` 로 하나씩 커밋 ([viewchanger.go:1332](SmartBFT/internal/bft/viewchanger.go#L1332)) | baseline SmartBFT 의 방식을 W 번 반복한 것 | 이식. 비용은 접두사 길이에 비례 ([viewchange-trace.md:328](SmartBFT_Pipeline/docs/notes/viewchange-trace.md#L328) 이 스스로 열린 문제로 적음) |
| e | 증거의 형태 | prepared 인증서(pre-prepare + 2f prepare) | 노드가 서명한 `ViewData` 안의 `prepared` 불리언. 판정은 seq 별 A1/A2/B ([viewchanger.go:1044](SmartBFT/internal/bft/viewchanger.go#L1044), [1047](SmartBFT/internal/bft/viewchanger.go#L1047)) | baseline SmartBFT 의 규칙을 seq 마다 적용 | 이식 |
| f | 재구성 | PBFT99 는 연 범위에서 멤버십 변경을 다루지 않음(미확인) | 설정 블록은 단독 처리(config barrier): 아래 순번이 모두 전달된 뒤 처리하고, 전달될 때까지 위 순번을 처리하지 않음 ([view.go:566](SmartBFT/internal/bft/view.go#L566)–[568](SmartBFT/internal/bft/view.go#L568), [588](SmartBFT/internal/bft/view.go#L588)–[590](SmartBFT/internal/bft/view.go#L590), 리더 쪽 [controller.go:596](SmartBFT/internal/bft/controller.go#L596)–[599](SmartBFT/internal/bft/controller.go#L599)) | Fabric 설정 블록이 이후 블록의 검증 규칙을 바꾼다 | 공학적 적응 |
| g | pre-prepare 재전송 | (해당 서술 미확인) | 리더가 미전달 슬롯의 pre-prepare 를 주기적으로 다시 보낸다 ([view.go:688](SmartBFT/internal/bft/view.go#L688)) | 접두사 규칙 때문에 pre-prepare 하나가 유실되면 그 위 전체가 멈춘다 | 접두사 규칙의 부작용을 메우는 패치 |

### 7.4 차이 c 가 만드는 문제: 버려지는 commit 인증서

PBFT 에서는 "어떤 복제본에서 prepared 된 순번은 뷰 체인지 뒤에도 같은 값으로 남는다" 가 순번마다 독립적으로 성립한다. 이 구현에서는 그렇지 않다. 다음 실행이 코드상 가능하다.

1. 리더가 s, s+1 을 제안한다. 모든 노드가 두 pre-prepare 를 처리하고 두 순번에 prepare 를 보낸다. 접두사 규칙은 pre-prepare 처리 순서만 강제하고 prepare·commit 진행은 슬롯별로 독립이다 ([view.go:573](SmartBFT/internal/bft/view.go#L573)–[586](SmartBFT/internal/bft/view.go#L586)).
2. s 의 prepare 메시지는 지연되고 s+1 의 prepare, commit 은 도착한다. s+1 은 2f+1 개의 commit 서명을 얻는다. s 는 아직 prepared 가 아니다.
3. 뷰 체인지가 일어난다. 정족수의 노드가 s 를 "있지만 prepared 아님" 으로 보고한다. 이 보고는 `noInFlightCount` 에 들어간다 ([viewchanger.go:1013](SmartBFT/internal/bft/viewchanger.go#L1013)–[1014](SmartBFT/internal/bft/viewchanger.go#L1014)). s 에서 B 가 성립하고 s, s+1 이 모두 폐기된다.

프로젝트 노트는 이 경우를 알고 있고([viewchange-trace.md:333](SmartBFT_Pipeline/docs/notes/viewchange-trace.md#L333)), 안전성을 "커밋" 이 아니라 "전달" 기준으로 다시 정의해 해결했다고 적는다([viewchange-trace.md:335](SmartBFT_Pipeline/docs/notes/viewchange-trace.md#L335), Lemma 4 [viewchange-trace.md:347](SmartBFT_Pipeline/docs/notes/viewchange-trace.md#L347)). 심사자가 여기서 물을 것은 세 가지다.

- **Lemma 4 의 전제.** 규칙 D1 은 "모든 노드는 seq > base+m 의 인증서를 버린다" 이다([viewchange-trace.md:337](SmartBFT_Pipeline/docs/notes/viewchange-trace.md#L337)). 비잔틴 노드는 버리지 않는다. commit 메시지는 모든 노드에 브로드캐스트되므로 비잔틴 노드도 s+1 의 서명 2f+1 개를 갖고 있을 수 있다.
- **그 인증서는 합의 밖에서도 유효한 블록 서명이다.** Fabric 에서 commit 서명은 블록 헤더, 서명자 식별자, `OrdererBlockMetadata`(뷰 메타데이터 포함)에 대한 서명이다([signer.go:42](wt-fabric-pipeline/orderer/consensus/smartbft/signer.go#L42)–[55](wt-fabric-pipeline/orderer/consensus/smartbft/signer.go#L55)). SmartBFT21 §III 도 "the block is signed during the consensus protocol, in the commit phase" 라고 적는다. 즉 버려진 s+1 은 "정족수 서명이 붙은, 전달된 적 없는 블록" 으로 남는다.
- **새 뷰의 s 가 옛 s 와 같은 헤더를 가지면 그 블록이 체인에 붙는다.** Fabric 블록 헤더는 번호, 직전 헤더 해시, 데이터 해시로 이루어진다. 새 리더가 같은 요청을 같은 순서로 다시 묶으면 헤더가 같아질 수 있고, 비잔틴 새 리더는 의도적으로 그렇게 할 수 있다. 그러면 옛 s+1 은 새 s 뒤에 해시가 맞는, 서명이 유효한 블록이 된다. 새 뷰의 s+1 이 다른 내용이면 같은 높이에 유효 서명 블록이 둘 존재한다.

이것이 실제 포크로 이어지는지는 **검증하지 않았다(가설)**. 피어와 orderer 의 sync 경로가 뷰 메타데이터의 연속성을 검사하는지 확인하지 않았고, 재현 테스트도 없다. 다만 다음은 코드와 노트로 확인된다. (1) baseline(W=1)에서는 commit 정족수가 완성된 제안이 폐기될 수 없다(2f+1 이 prepared 이면 어느 정족수에서도 B 가 성립하지 않는다). (2) W>1 에서는 폐기될 수 있다. (3) 노트의 안전성 논증은 합의 경로의 전달만 다루고 sync 경로와 외부 검증자를 다루지 않는다. 이 세 가지만으로도 심사자는 "PBFT 의 불변식을 약화시킨 설계이며 안전성 증명이 불완전하다" 고 쓸 수 있다. 상세 검증은 뷰 체인지 담당 리뷰(04)와 맞춰 봐야 한다.

참고로 이 문제를 구조적으로 막는 방법이 있다. "commit(k) 은 commit(k−1) 을 보낸 뒤에만 보낸다" 는 규칙을 추가하면, s+1 의 commit 인증서가 존재할 때 정직 노드 f+1 개 이상이 s 이하 전부를 prepared 로 보고하므로 s 에서 B 가 성립할 수 없다. 노트는 "prepared(k−1) 을 prepare(k) 의 조건으로 두면 파이프라인이 반쯤 직렬화된다" 는 이유로 더 강한 조건을 기각했지만([viewchange-trace.md:339](SmartBFT_Pipeline/docs/notes/viewchange-trace.md#L339)), commit 단계에만 거는 조건은 검토한 흔적을 찾지 못했다. 이 규칙의 성능 비용과 정확성은 내가 검증한 것이 아니라 추론이다. 채택한다면 그 규칙과 증명이 이 논문에서 가장 "프로토콜다운" 부분이 된다.

---

## 8. Mir-BFT, ISS, HotStuff, Kauri 등과 비교해 새로 설계한 것이 있는가

### 8.1 프로토콜별 판정

**Mir-BFT, ISS.** Mir 는 PBFT 의 워터마크를 그대로 두고("the range of request sequence numbers which the primary/leader can propose concurrently") 순번을 에폭 리더들에게 round-robin 으로 나눠 여러 리더가 병렬로 제안하게 한다. 비정상 에폭 전환은 PBFT 뷰 체인지 구조를 따르고(EPOCH-CHANGE 가 "follows the structure of a PBFT VIEW-CHANGE message"), 전달은 순번 순서이며, 리더 집합 크기가 1 이면 PBFT 로 환원된다고 스스로 적는다(Mir [본문]). ISS 는 리더 기반 프로토콜(PBFT, HotStuff, Raft)을 감싸 다중 리더로 만드는 일반 구성이다(ISS [초록]). 이 구현은 리더가 하나이고 rotation 을 금지한다([config.go:216](SmartBFT/pkg/types/config.go#L216)–[219](SmartBFT/pkg/types/config.go#L219)). 따라서 병렬성의 형태만 보면 "리더 1개인 Mir" 의 부분집합이다. Mir 에 없는 것은 해시 체인 제약 아래의 접두사 처리뿐이다. Mir 는 Fabric 통합을 서술하지 않는다(연 범위에서).

**HotStuff, chained HotStuff.** chained HotStuff 는 매 prepare 단계마다 뷰를 바꾸고("so each proposal has its own view") 한 블록에 대한 QC 가 조상 블록의 다음 단계 역할을 겸한다. 커밋은 three-chain 이 완성될 때 일어나고 조상을 순서대로 실행한다. 새 리더는 n−f 개의 new-view 에서 가장 높은 QC 를 고르며 별도의 뷰 체인지 하위 프로토콜이 없다(HotStuff [본문]). 이 구현은 "아직 전달되지 않은 직전 제안에 해시로 이어지는 제안" 을 쓴다는 점에서 chained 계열과 같은 상황에 있지만([controller.go:606](SmartBFT/internal/bft/controller.go#L606)–[610](SmartBFT/internal/bft/controller.go#L610), [assembler.go:50](wt-fabric-pipeline/orderer/consensus/smartbft/assembler.go#L50)), 투표 규칙은 체인을 쓰지 않는다. s+1 에 대한 commit 정족수가 s 에 대해 아무것도 보장하지 않는다. chained 프로토콜은 "자손에 대한 투표가 조상을 확정한다" 로 이 문제를 처음부터 피한다. 심사자는 "체인으로 묶인 제안을 쓰면서 왜 체인 기반 커밋 규칙을 쓰지 않았는가, 7.4 의 문제는 그 대가가 아닌가" 를 묻는다. 정직한 답은 "PBFT 형 라이브러리의 메시지 형식과 Fabric 의 서명 형식을 바꾸지 않기 위해서" 이고, 이는 공학적 제약이지 설계상의 우위가 아니다.

**Kauri.** 선행 원고(Kauri-pre)는 트리로 전파·집계하고, 한 라운드 안에 여러 합의 인스턴스를 시작한다. 파이프라인 깊이는 "pipelining stretch" 로 조절하며 이는 "a multiplicative factor that is applied to the base pipelining of HotStuff" 이다(§VIII-C). 병렬 인스턴스 수의 상한을 루트의 유휴 시간과 처리 시간의 비로 모델링한다(§VI-C). stretch 는 정적이고, "this could be automatically adapted at runtime, which we leave for future work" 라고 적는다(§VII). SOSP 판 초록은 "a novel pipelining technique" 와 HotStuff 대비 최대 28× 를, TOCS 2026 판 서지 초록은 최대 58× 를 적는다(Kauri [초록]). 이 구현과 원리는 같다. 한 인스턴스가 왕복을 기다리는 유휴 시간에 다음 인스턴스를 시작한다. Kauri 는 깊이를 고르는 모델을 제시하고, 이 구현은 모델도 없고 동작하는 적응 규칙도 없다(아래 적응형 절). TOCS 2026 판이 런타임 깊이 적응을 포함하는지는 **미확인**이며, 포함한다면 "adaptive pipelining" 주장에 대한 직접 선행 기술이 된다. 투고 전에 반드시 확인해야 한다.

**BFT-SMaRt.** 본문 미확인. SmartBFT21 은 자신의 알고리즘이 "mostly based on the well known PBFT and BFT-SMaRt protocols" 이고, Raft 대비 성능 격차의 원인을 "the lack of pipelining in the BFT-SMaRt protocol" 이라고 적는다(§IV, §VI.D). 즉 SmartBFT 원저자들이 2021 년에 이미 "파이프라이닝이 빠져 있다" 를 한계로 명시했다. 이 작업은 원저자가 지목한 빈칸을 채운 것이다. 동기로는 좋고 신규성으로는 불리하다. "누구나 다음에 할 일" 로 읽힌다.

**ResilientDB (RDB).** PBFT 의 합의를 순번 간 병렬로 진행하고("allow ordering of multiple client requests to happen in parallel", §IV-E) 실행은 순서대로 한다. 블록의 직전 해시는 실행 스레드가 순서대로 실행하면서 만든다("can easily hash this previous block and store this hash in the new block", §IV-F). 즉 해시 체인을 합의 **뒤** 에 붙여서 PBFT 의 비순차 합의를 그대로 쓴다. 이 구현의 접두사 규칙, 접미사 폐기, 배리어는 모두 "해시 체인이 제안 **안** 에 있다" 는 Fabric 의 선택에서 나온다. 심사자는 "체인을 합의 밖으로 빼면 이 모든 복잡성이 사라지는데 왜 그렇게 하지 않았나" 를 묻는다. 답은 commit 서명이 블록 헤더 서명을 겸해야 추가 라운드가 없다는 것(SmartBFT21 §III, §VII.B "reduces the number of communication rounds to three")인데, 논문에 이 설계 공간 비교가 없으면 약점이 된다.

**RCC, SBFT, Narwhal/Bullshark.** RCC 는 primary-backup 합의를 여러 인스턴스로 동시에 돌리는 패러다임이다(RCC [초록]). SBFT 는 collector 와 threshold signature 로 통신을 선형으로 줄인다(SBFT [초록]). Narwhal 은 트랜잭션 전파를 순서화에서 분리하고(Narwhal [초록]), Bullshark 는 DAG 를 해석해 추가 통신 없이 순서를 정한다(Bullshark [초록]). 이들은 다중 리더, 서명 집계, 전파 분리로 처리량을 올리는 계열이라 이 구현과 직접 겹치지 않는다. 그러나 심사자는 "2026 년에 단일 리더 PBFT 창을 다시 구현한 것이 이 계열에 비해 어떤 가치가 있나" 를 물을 것이고, 답은 "Fabric 의 서명·블록 형식과 운영 중인 라이브러리를 유지한 채 얻는 이득" 밖에 없다. 이들과의 성능 비교는 이 프로젝트에 없다.

### 8.2 새로 설계한 것

선행 프로토콜 어디에도 그대로 있지 않은 것은 다음 넷이다. 모두 "제안이 미전달 직전 제안의 해시를 담는다" 는 제약의 결과다.

1. 접두사 규칙 D2: 낮은 순번의 pre-prepare 처리를 높은 순번 처리의 조건으로 둔다.
2. 접두사 보존, 접미사 폐기 뷰 체인지와 전달 기준 안전성 정의.
3. 직전 제안을 조립기·검증기에 넘기는 선택적 API ([dependencies.go:96](SmartBFT/pkg/api/dependencies.go#L96)–[110](SmartBFT/pkg/api/dependencies.go#L110)).
4. 설정 블록 배리어 ([dependencies.go:81](SmartBFT/pkg/api/dependencies.go#L81)–[88](SmartBFT/pkg/api/dependencies.go#L88)).

1 과 2 만 프로토콜 수준이고, 3 과 4 는 통합 설계다. 2 는 7.4 의 이유로 "신규" 가 아니라 "PBFT 규칙의 약화된 변형" 으로 읽힐 위험이 크다.

---

## 기존 연구 비교표

셀은 확인한 사실만 적었다. 각 열의 출처: SmartBFT(original) = SmartBFT21 본문과 `wt-baseline` 코드, PBFT = PBFT99 §4, Mir-BFT = Mir 본문, HotStuff = HotStuff 본문, Kauri = Kauri-pre 본문(SOSP·TOCS 판 본문은 미확인이므로 선행 원고 기준임을 명시), 제안 기법 = `SmartBFT` 코드.

| 항목 | SmartBFT (original) | PBFT | Mir-BFT | HotStuff | Kauri | 제안 기법 |
|---|---|---|---|---|---|---|
| 리더 모델 | 뷰당 단일 리더, 뷰 체인지로 교체 (§II.C). 코드에는 rotation 옵션이 있음 | 뷰당 단일 primary | 에폭마다 여러 리더가 병렬 제안, 순번을 리더에 round-robin 분할 | 뷰의 결정적 함수로 리더 선정. chained 판은 제안마다 뷰가 바뀜 | 트리의 루트가 리더 (선행 원고 §IV) | 뷰당 단일 고정 리더. W>1 이면 rotation 금지 ([config.go:216](SmartBFT/pkg/types/config.go#L216)) |
| 동시 인스턴스, 파이프라이닝 형태 | 없음. "there is only a single proposed transaction by a given leader at any point in time" (§II.C). 코드: 현재/다음 2칸 ([view.go:114](wt-baseline/internal/bft/view.go#L114)–[116](wt-baseline/internal/bft/view.go#L116), [227](wt-baseline/internal/bft/view.go#L227)), 토큰 1개 ([controller.go:123](wt-baseline/internal/bft/controller.go#L123)) | 워터마크 [h, H] 안의 순번을 동시에 진행. 비순차 커밋 가능 | PBFT 워터마크를 유지하고 리더별 순번 분할로 병렬화 | 단계 피기백: 한 블록의 QC 가 조상의 다음 단계를 겸함. 깊이는 three-chain 구조로 고정 | 한 라운드 안에 여러 인스턴스 시작. 깊이는 "pipelining stretch" (HotStuff 기본 파이프라이닝의 배수), 정적 설정 (선행 원고 §VI–VIII) | 한 뷰 안 W 개 슬롯. 처리 창 `[low, low+W)`, 보관 `[low+W, low+4W]` ([view.go:419](SmartBFT/internal/bft/view.go#L419)). pre-prepare 처리는 접두사 순서 |
| 결정당 통신 복잡도 | 점근 분석 없음. 3단계 브로드캐스트. "an additional communication round (3 vs. 2)" (§II.A) | prepare, commit 을 모든 복제본이 멀티캐스트. 점근 표기는 연 범위에서 미확인 | 연 범위에서 식 미제시 (미확인) | 단계당 O(n) authenticator. 연쇄 리더 실패 시 최악 O(n²) | 명시적 상한 미제시. 루트의 전파 시간을 fanout m 에 비례하도록 줄임 (선행 원고 §VI-C) | baseline 과 같은 메시지 패턴이 W 개 동시에 흐름. 복잡도 개선 없음. 추가로 리더가 미전달 pre-prepare 를 주기적으로 재브로드캐스트 ([view.go:688](SmartBFT/internal/bft/view.go#L688)) |
| 뷰 체인지 메커니즘과 비용 | view-change, view-data, new-view 3종. in-flight 가 1건이라 "dramatically simplifies the view change sub-protocol" (§II.C) | VIEW-CHANGE 가 prepared 인증서 집합 P 를 운반. NEW-VIEW 가 min-s..max-s 전 순번의 pre-prepare 를 재발행, 빈 순번은 null request | 비정상 에폭 전환은 PBFT 뷰 체인지 구조. 정상 전환은 경량 | 별도 하위 프로토콜 없음. 새 리더가 n−f 개 new-view 의 최고 QC 선택 | 트리 재구성. f+1 개 bin 으로 f+1 회 안에 robust tree (선행 원고 §V) | `ViewData.in_flight` 에 최대 W 개 제안 본문 ([messages.proto:66](SmartBFT/smartbftprotos/messages.proto#L66)–[80](SmartBFT/smartbftprotos/messages.proto#L80)). seq 별 A1/A2/B, 연속 접두사만 보존, 접미사 폐기 ([viewchanger.go:993](SmartBFT/internal/bft/viewchanger.go#L993)). 접두사는 새 뷰 전에 순차 커밋 ([viewchanger.go:1332](SmartBFT/internal/bft/viewchanger.go#L1332)). 메시지 크기와 소요 시간이 W 에 비례 |
| 순서, 전달 규칙 | 순차. 리더는 이전 블록이 커밋된 뒤 다음 블록 시작 (§VI.C) | 커밋은 비순차 가능, 실행은 낮은 순번이 모두 실행된 뒤 | 순번 순서로 전달 | three-chain 커밋 시 조상을 순서대로 실행 | HotStuff 규칙을 따름. 파이프라인된 블록에 대한 별도 규칙 서술 없음 (선행 원고) | prepare, commit 은 슬롯별 독립. 전달은 low 슬롯이 committed 일 때만 ([view.go:1304](SmartBFT/internal/bft/view.go#L1304)). 중복 전달 방지 게이트 ([controller.go:1249](SmartBFT/internal/bft/controller.go#L1249)) |
| 배칭 정책 | 리더가 배치를 만들어 assembler 호출 (§III). 평가는 100/250/500/1000 tx/block 정적 | PBFT99 연 범위에 없음. 구현은 congestion window 로 발행을 늦추고 밀린 요청을 한 pre-prepare 에 묶음 (Chondros11 §2.1, 2차 출처). 1차 출처 미확인 | 크기 또는 타임아웃. 최대 4000 요청, 타임아웃 500 ms/1 s/2 s | 고정 배치 100/400/800. 부하에 맞춘 배치 조절을 가능한 최적화로 언급만 (§8.2) | 블록 100 Kb, 400 연산 (선행 원고 §VIII-A) | 정적 배치가 기본. 선택 옵션 `AdaptiveBatch` ([config.go:95](SmartBFT/pkg/types/config.go#L95), [batchtuner.go:266](SmartBFT/internal/bft/batchtuner.go#L266)) |
| 크래시 복구 (WAL) | 플러그형 WAL, 기본 구현은 "maintains only the latest state" (§IV.D) | 미확인 (PBFT99 §4 범위에 없음) | 미확인 | 연 범위에서 논의 없음 | 논의 없음 (선행 원고) | 슬롯별 레코드, `seq == low` 일 때만 절단 ([view.go:820](SmartBFT/internal/bft/view.go#L820)), 복원 시 seq 별 fold 와 체크포인트 필터, 연속성 검사 ([state.go:375](SmartBFT/internal/bft/state.go#L375), [417](SmartBFT/internal/bft/state.go#L417)–[470](SmartBFT/internal/bft/state.go#L470)) |
| 재구성 처리 | 암묵적. 커밋마다 Reconfig 를 받아 변경 시 "restarts all of its components" (§IV.B) | 미확인 (PBFT99 연 범위에 없음) | 체크포인트에서 효력 발생 (§5.8) | 연 범위에서 논의 없음 | 멤버십 변경 논의 없음 (선행 원고) | 설정 블록 배리어: 단독 처리, 전후로 파이프라인을 비움 ([view.go:566](SmartBFT/internal/bft/view.go#L566), [controller.go:994](SmartBFT/internal/bft/controller.go#L994), Fabric 쪽 [verifier.go:133](wt-fabric-pipeline/orderer/consensus/smartbft/verifier.go#L133)) |
| 논문에 보고된 평가 환경 | 4/7/10 노드, LAN 과 10개 지역 WAN, Fabric Raft 와 비교 (§VI) | 미확인 (평가 절을 열지 않음) | 100 노드, 1 Gbps WAN | EC2 c5.4xlarge, 지연 1 ms 미만, BFT-SMaRt 와 비교 | N=100/200/400, Grid'5000 물리 장비 12대와 netem, RTT 20/100/200 ms (선행 원고 §VIII) | orderer 4대, 피어 1대, 노트북 1대의 Docker Desktop, orderer 사이에만 netem ([README.md:34](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md#L34)). 다중 호스트 측정 없음 ([progress.md:85](SmartBFT_Pipeline/docs/progress.md#L85)). 비교 대상은 자기 baseline 뿐 |

마지막 행이 이 투고의 가장 약한 칸이다. 비교표의 다른 열은 수십~수백 노드, 물리 다중 호스트 또는 실제 WAN 이다.

---

## 9. "이식한 부분" 과 "독자 설계한 부분" 을 분리할 수 있는가

분리할 수 있다. 분리하면 독자 설계 쪽이 얇다는 것이 드러난다. 그래도 논문에는 이 표를 그대로 실어야 한다. 심사자가 스스로 이 표를 만들게 두면 결과가 더 나쁘다.

| 메커니즘 | 가장 가까운 선행 기술 (출처) | 이식한 것 | 이 작업 고유의 것 | 신규성 판정 |
|---|---|---|---|---|
| 순번 창과 슬롯별 3단계 ([view.go:150](SmartBFT/internal/bft/view.go#L150), [555](SmartBFT/internal/bft/view.go#L555)) | PBFT 워터마크 (PBFT99 §4.2–4.3), Mir 가 유지한 워터마크 | 창 안 동시 진행, 비순차 커밋, 순차 전달 | low 가 전달마다 전진 | 없음 |
| 창 밖 메시지 보관 4W, backlog 16W ([util.go:744](SmartBFT/internal/bft/util.go#L744), [765](SmartBFT/internal/bft/util.go#L765)) | PBFT 의 high watermark 까지의 로그 (코드 주석이 직접 인용) | 보관 개념 | 상수 4, 16 의 선택. 근거는 실험적 | 없음 |
| 리더 토큰 세마포어와 `proposerLoop` ([controller.go:550](SmartBFT/internal/bft/controller.go#L550), [936](SmartBFT/internal/bft/controller.go#L936)) | PBFT 창 크기, PBFT 구현의 congestion window (Chondros11 §2.1), Paxos 의 window size (SS13: "the number of instances executed in parallel must be limited") | 동시 인스턴스 수 상한 | 기존 cap-1 채널을 cap-W 로 일반화, 복원·배리어와의 회계 규칙 (R1, R2) | 공학적 적응 |
| 요청 풀 예약 ([controller.go:594](SmartBFT/internal/bft/controller.go#L594)) | 선행 출처 미확인 (구현 세부) | — | in-flight 제안의 요청을 다음 배치에서 제외 | 공학적 적응 |
| 접두사 규칙 D2 ([view.go:500](SmartBFT/internal/bft/view.go#L500)–[503](SmartBFT/internal/bft/view.go#L503)) | chained HotStuff 의 부모 연결 제안(HotStuff). ResilientDB 는 해시를 실행 시점에 붙여 이 제약을 피함 (RDB §IV-F) | "부모를 알아야 자식을 검증한다" 는 체인 프로토콜의 일반 사실 | PBFT 형 슬롯별 정족수에 순서 조건을 pre-prepare 처리 단계에만 건 것 | 제한적 신규성 |
| 미전달 직전 제안에 이어 붙이는 조립·검증 API ([dependencies.go:96](SmartBFT/pkg/api/dependencies.go#L96), [105](SmartBFT/pkg/api/dependencies.go#L105)) | chained HotStuff 의 미커밋 부모 위 제안 | 개념 | 기존 `Assembler`/`Verifier` 를 깨지 않는 선택적 확장, Fabric 구현 ([verifier.go:112](wt-fabric-pipeline/orderer/consensus/smartbft/verifier.go#L112)) | 공학적 적응 |
| 다중 in-flight 뷰 체인지: seq 별 A1/A2/B ([viewchanger.go:993](SmartBFT/internal/bft/viewchanger.go#L993)) | PBFT VIEW-CHANGE 의 P 집합 (PBFT99 §4.4), baseline SmartBFT 의 `CheckInFlight` | 순번별 증거 수집, A/B 판정 규칙 자체 | 규칙을 seq 마다 반복 적용 | 없음 (이 행만 보면) |
| 연속 접두사 보존, 접미사 폐기 D1, 전달 기준 안전성 ([viewchanger.go:1057](SmartBFT/internal/bft/viewchanger.go#L1057), [controller.go:492](SmartBFT/internal/bft/controller.go#L492)) | PBFT 는 null request 로 구멍을 메우고 버리지 않음 (PBFT99 §4.4). chained HotStuff 는 최고 QC 의 가지만 남김 | — | 해시 체인 때문에 null 채우기가 불가능한 상황에서의 대안 규칙, Lemma 1–5 | 제한적 신규성. 단 7.4 의 반론이 해소되지 않으면 결함으로 평가됨 |
| 접두사를 새 뷰 전에 순차 커밋 ([viewchanger.go:1332](SmartBFT/internal/bft/viewchanger.go#L1332)) | baseline SmartBFT `commitInFlightProposal` | 전부 | 반복 호출 | 없음 |
| 슬롯별 WAL 과 창 복원 ([state.go:198](SmartBFT/internal/bft/state.go#L198), [375](SmartBFT/internal/bft/state.go#L375), [417](SmartBFT/internal/bft/state.go#L417)) | baseline SmartBFT WAL ("maintains only the latest state", SmartBFT21 §IV.D). 다른 프로토콜의 복구 서술은 미확인 | 로그 형식 | 절단 조건 `seq == low`, 체크포인트 필터, 연속성 검사 | 공학적 적응 |
| 설정 블록 배리어 ([view.go:596](SmartBFT/internal/bft/view.go#L596), [controller.go:986](SmartBFT/internal/bft/controller.go#L986)–[1006](SmartBFT/internal/bft/controller.go#L1006)) | Mir 의 체크포인트 시점 재구성 적용 (Mir §5.8) | "재구성 경계에서 병렬 진행을 끊는다" 는 생각 | 블록 종류로 판정하는 배리어와 토큰 주차 | 공학적 적응 |
| 리더의 pre-prepare 주기 재전송 ([view.go:688](SmartBFT/internal/bft/view.go#L688)) | 선행 출처 미확인. 일반적인 재전송 | — | 접두사 규칙의 liveness 구멍을 메움 | 공학적 적응 |
| 적응형 깊이 `DepthGovernor` ([depthgovernor.go:52](SmartBFT/internal/bft/depthgovernor.go#L52)–[68](SmartBFT/internal/bft/depthgovernor.go#L68)) | AIMD (CJ89), etcd-raft 의 팔로워별 in-flight 창 (`MaxInflightMsgs`, `Inflights`) | +1 증가, 절반 감소. 느린 수신자에 맞춰 송신을 줄이는 흐름 제어 | 팔로워 지연을 신호로 사용 | 없음 |
| 적응형 배치 `BatchTuner` ([batchtuner.go:70](SmartBFT/internal/bft/batchtuner.go#L70)–[80](SmartBFT/internal/bft/batchtuner.go#L80), [370](SmartBFT/internal/bft/batchtuner.go#L370)) | PBFT 배칭 파라미터의 피드백 제어 (deSa13), 복제 서버용 적응 배칭 (FH06), PBFT 구현의 부하 연동 배칭 (Chondros11) | 피드백으로 배치 크기와 타임아웃 조절 | 채움 비율과 EWMA 지연 가드의 조합, 상수값 | 없음 |
| W=1 바이트 동일성과 원본 결함 2건 보고 ([decisions-2026-11-04.md:135](SmartBFT_Pipeline/docs/notes/decisions-2026-11-04.md#L135), [decisions-2026-12-03.md:13](SmartBFT_Pipeline/docs/notes/decisions-2026-12-03.md#L13)) | — | — | 검증 방법론과 부산물 | 알고리즘 신규성은 아님. 시스템 논문의 신뢰성 근거 |

"신규" 로 판정한 행은 없다. "제한적 신규성" 이 둘이고 둘 다 해시 체인 제약에서 나온 같은 뿌리다.

---

## 10. 시퀀스별 합의 상태 관리와 결정 순서 보장의 차별점

**시퀀스별 상태.** 차별점이 없다. PBFT 의 메시지 로그는 정의상 (뷰, 순번)별이고, Mir 도 같다. baseline SmartBFT 가 "현재/다음" 2칸으로 줄여 놓았던 것([view.go:114](wt-baseline/internal/bft/view.go#L114)–[116](wt-baseline/internal/bft/view.go#L116))을 `map[uint64]*seqState` 로 되돌린 것이다([view.go:150](SmartBFT/internal/bft/view.go#L150), [191](SmartBFT/internal/bft/view.go#L191)). 논문에서 "per-sequence consensus state management" 를 기여로 쓰면 심사자는 PBFT §4.2 를 인용하고 끝낸다. 이것은 리팩터링이다.

**결정 순서 보장.** 절반만 차별점이 있다.

- 전달 순서 게이트([view.go:1304](SmartBFT/internal/bft/view.go#L1304))는 PBFT 의 "낮은 순번이 모두 실행된 뒤 실행" 과 같다. ResilientDB 도 같은 방식이다(RDB §IV-F "we ensure execution happens in order"). 차별점 없음.
- 차별점은 **검증 순서 의존성**이다. PBFT 와 ResilientDB 에서 순번 k 의 요청은 k−1 의 내용과 무관하게 검증된다. 여기서는 제안 k 가 제안 k−1 의 헤더 해시를 담으므로 k 의 검증이 k−1 의 pre-prepare 를 요구한다([view.go:972](SmartBFT/internal/bft/view.go#L972)–[981](SmartBFT/internal/bft/view.go#L981)). 그래서 순서가 전달 단계뿐 아니라 pre-prepare 처리 단계에도 걸린다(접두사 규칙). 그리고 이 의존성이 뷰 체인지까지 번져 "구멍이 생기면 그 위를 버린다" 가 된다.

정확히 쓰면 이렇다. "순번별 상태 관리와 순차 전달은 PBFT 와 같다. 다른 점은 제안 간 해시 의존성 때문에 순서 조건이 pre-prepare 처리와 뷰 체인지 복구에도 걸린다는 것이다." 이 한 문장이 이 프로젝트의 프로토콜 수준 차별점 전부다.

비용도 같이 적어야 한다. 접두사 규칙 때문에 pre-prepare 하나의 유실이 창 전체를 멈추고([view.go:563](SmartBFT/internal/bft/view.go#L563)–[565](SmartBFT/internal/bft/view.go#L565)), 이를 메우려고 리더가 제안 본문을 주기적으로 다시 보낸다([view.go:688](SmartBFT/internal/bft/view.go#L688)). PBFT 에는 이 head-of-line blocking 이 pre-prepare 단계에는 없다. 심사자는 이것을 "PBFT 보다 나쁜 점" 으로 적을 수 있다.

---

## 11. 방어 가능한 기여 (최대 3개)와 가장 강한 반론

### 기여 1. 해시 체인 제안 아래의 창 프로토콜: 접두사 규칙과 접두사 보존 뷰 체인지

내용: 제안이 미전달 직전 제안의 해시를 담고 commit 서명이 블록 서명을 겸하는 조건에서, PBFT 창을 (a) pre-prepare 접두사 처리, (b) seq 별 A/B 판정과 연속 접두사 보존, (c) 접미사 폐기, (d) 전달 기준 안전성 정의로 바꾼 설계와 그 논증(Lemma 1–5), W=1 환원.

가장 강한 반론: "이것은 PBFT 뷰 체인지를 약화시킨 변형이다. PBFT 는 prepared 된 순번을 버리지 않는데 이 설계는 commit 정족수가 완성된 순번도 버린다. 안전성 논증은 정직 노드가 인증서를 파기한다는 가정(D1)과 합의 경로의 전달만 다룬다. 비잔틴 노드가 보관한 정족수 서명 블록이 sync 경로나 피어에서 어떻게 거부되는지에 대한 논증이 없다(7.4). 증명은 노트 수준의 Lemma 이고 TLA+ 나 Ivy 같은 기계 검증이 없으며, liveness 는 노트가 스스로 '별도' 라고 적었다([viewchange-trace.md:349](SmartBFT_Pipeline/docs/notes/viewchange-trace.md#L349)). chained HotStuff 는 같은 문제를 체인 기반 투표로 더 깔끔하게 푼다."

방어하려면: 7.4 의 시나리오를 테스트로 재현하거나 불가능함을 증명한다. 가능하다면 commit 순서 규칙 같은 보강을 넣고 그것을 기여의 중심으로 삼는다. 안전성 명세를 모델 검사한다.

### 기여 2. 운영 중인 single-in-flight BFT 라이브러리에 창을 넣은 경험: 암묵적 불변식의 목록과 제거 방법

내용: "한 번에 제안 하나" 라는 가정이 박혀 있던 지점 12곳의 목록([00-summary.md:11](SmartBFT_Pipeline/docs/notes/00-summary.md#L11)), 각각의 해소 방법(토큰, 슬롯, 풀 예약, WAL, 뷰 체인지, 조립·검증 API, 배리어), W=1 에서 원본과 바이트 수준으로 같은 동작을 유지하는 검증 방법, 그 과정에서 찾아 upstream 에 보고한 원본 결함.

가장 강한 반론: "구현 보고서다. 일반화할 수 있는 통찰이 없다. 한 코드베이스의 리팩터링 기록이고, upstream 에 병합되지도 않았다. SCIE 저널의 연구 논문이 아니라 기술 보고서나 워크숍 경험 논문의 분량이다."

방어하려면: 목록을 "PBFT 형 라이브러리에서 창을 막는 의존성의 분류" 로 추상화하고, 다른 single-in-flight 구현 하나 이상에서 같은 분류가 성립하는지 보인다. upstream 메인테이너의 검토나 병합 기록을 확보한다.

### 기여 3. Fabric 순서화 서비스에서 파이프라이닝이 듣는 조건의 실측과 부정적 결과

내용: orderer 간 RTT 가 있을 때 W 에 따라 처리량이 오르고(RTT 20/50/100 ms 에서 W=4 가 baseline 의 2.54×/3.77×/4.18×, [progress.md:67](SmartBFT_Pipeline/docs/progress.md#L67)), RTT 0 에서는 이득이 없다는 결과. 그리고 적응형 깊이는 이득을 보인 셀이 없고([progress.md:72](SmartBFT_Pipeline/docs/progress.md#L72)), 적응형 배치는 정적 배치를 이기지 못한다는([progress.md:78](SmartBFT_Pipeline/docs/progress.md#L78)) 정직한 부정적 결과.

가장 강한 반론: "LAN 에서는 배칭으로 충분하고 WAN 에서는 파이프라이닝이 필요하다는 것은 Paxos 에 대해 이미 분석 모델과 함께 알려졌다(SS12/SS13 초록). SmartBFT 원논문이 '파이프라이닝 부재' 를 성능 격차의 원인으로 지목했으니 결과는 예측된 것이다. 평가는 orderer 4대, 피어 1대, 노트북 한 대의 Docker 와 netem 이고, 프로젝트 문서가 반복 편차 10 % 이상과 호스트 상한을 스스로 적고 있다([README.md:27](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md#L27), [progress.md:86](SmartBFT_Pipeline/docs/progress.md#L86)). 다중 호스트도, 다른 프로토콜과의 비교도, W 를 고르는 모델도 없다."

방어하려면: 다중 호스트 재측정, 반복 수와 신뢰구간, n 을 키운 실험, 적어도 Fabric Raft 와의 비교, W 선택 기준(지연과 처리 시간의 비로 본 간단한 모델)을 추가한다.

세 기여 중 1 이 서야 논문이 "프로토콜을 다룬 논문" 이 된다. 1 이 무너지면 2 와 3 만으로는 SCIE 저널의 신규성 기준을 넘기 어렵다.

---

## 12. "파이프라이닝 자체는 잘 알려져 있다" 는 심사평에 어떻게 답할 것인가

### 12.1 먼저 인정할 것

반박하지 말고 인정한다. 원고의 서론과 관련 연구에 다음을 직접 쓴다.

- 창 안 동시 인스턴스는 PBFT 에 있다(PBFT99 §4.2).
- 다중 리더 병렬화(Mir, ISS, RCC), 체인 파이프라이닝(HotStuff), 트리 위 파이프라이닝과 깊이 모델(Kauri)이 있다.
- Paxos 에서 배칭과 파이프라이닝의 조합은 분석 모델까지 있다(SS12/SS13).
- SmartBFT 원저자들이 파이프라이닝 부재를 한계로 적었다(SmartBFT21 §VI.D).

### 12.2 살아남을 수 있는 프레이밍

1. **시스템·경험 논문.** "PBFT 창을 운영 중인 single-in-flight 라이브러리에 되돌려 넣을 때 무엇이 막는가, 그리고 Fabric 의 블록 체인 구조가 그 창을 어떻게 바꾸는가." 어려웠던 점을 구체적으로 적는다: 헤더로 이어진 제안의 뷰 체인지(접두사 보존, 접미사 폐기), WAL 창 복원(절단 조건과 체크포인트 필터), 설정 블록 배리어, 직전 제안을 넘기는 API, W=1 동작 보존. 답변 문장 예: "본 논문은 파이프라이닝을 제안하지 않는다. 제안 간 해시 의존성과 서명 겸용이라는 Fabric 의 제약이 PBFT 창의 어느 규칙을 그대로 쓸 수 없게 만드는지(null request, 순번 독립 검증)를 밝히고, 그 대체 규칙과 안전성 논증, 구현, 실측을 제시한다."
2. **제약 아래의 프로토콜 변형 논문.** 기여 1 을 중심에 두고, 7.4 를 해소한 규칙과 기계 검증된 안전성 명세를 낸다. 이 경우에만 "프로토콜 기여" 라는 말을 쓸 수 있다. 지금 상태로는 부족하다.
3. **설계 공간 비교를 포함한 실측 논문.** "해시를 합의 뒤에 붙이는 방식(ResilientDB)", "체인 기반 투표(HotStuff)", "제안 안의 해시와 슬롯별 정족수(이 작업)" 를 같은 기준으로 놓고 Fabric 에서 세 번째를 택할 때의 비용과 이득을 잰다. 다중 호스트 실험이 전제다.

### 12.3 심사를 통과하지 못할 프레이밍

- "새로운 BFT 합의 프로토콜 PipeBFT". 합의 규칙은 PBFT/SmartBFT 의 것이고 바뀐 것은 창과 복구 규칙의 변형이다.
- "SmartBFT 에 파이프라이닝을 처음 도입". 사실일 수 있어도(다른 구현이 있는지는 검색에서 찾지 못했다, 부재의 증명은 아님) "특정 코드베이스에서 처음" 은 저널 신규성이 아니다.
- "시퀀스별 합의 상태 관리" 를 기여로 내세우는 것(10절).
- "새로운 적응형 파이프라이닝/배칭 알고리즘". 프로젝트 자신의 측정이 이득을 보이지 못했다. 제어 법칙은 AIMD 와 채움 비율 휴리스틱이고 수렴이나 안정성 분석이 없다.
- "PBFT 대비 통신 복잡도 개선" 류의 암시. 결정당 메시지 수는 baseline 과 같고 재전송이 추가됐다.
- "Mir-BFT, HotStuff, Kauri 보다 우수". 비교 실험이 없다.
- 단일 호스트 netem 결과를 "WAN 성능" 으로 부르는 것.
- "안전성 증명 완료". 노트 수준의 Lemma 이고 liveness 는 열려 있다.

---

## 44. 문헌에 이미 제안된 알고리즘을 그대로 적용한 부분

| 구현 요소 | 그대로 가져온 원천 |
|---|---|
| 창 안 동시 3단계, 비순차 커밋, 순차 전달 ([view.go:555](SmartBFT/internal/bft/view.go#L555), [1304](SmartBFT/internal/bft/view.go#L1304)) | PBFT 정상 동작과 워터마크 (PBFT99 §4.2–4.3) |
| 창 위 메시지 보관 ([util.go:736](SmartBFT/internal/bft/util.go#L736)–[744](SmartBFT/internal/bft/util.go#L744)) | PBFT 의 high watermark 까지의 로그. 코드 주석이 명시 |
| 리더의 동시 제안 수 상한 ([controller.go:1064](SmartBFT/internal/bft/controller.go#L1064)) | PBFT 창 크기, Paxos window size (SS13), PBFT 구현의 congestion window (Chondros11, 2차 출처) |
| 한 순번에 pre-prepare 하나만 수락 ([view.go:651](SmartBFT/internal/bft/view.go#L651)) | baseline SmartBFT 의 동작(용량 1 채널, 뒤에 온 것은 버림)을 슬롯별로 옮긴 것. PBFT 의 대응 조건은 인용 미확인 |
| 뷰 체인지에서 순번별 증거를 모아 판정 ([viewchanger.go:993](SmartBFT/internal/bft/viewchanger.go#L993)) | PBFT P 집합 (PBFT99 §4.4)과 baseline SmartBFT 의 A1/A2/B 규칙. seq 루프만 추가 |
| in-flight 제안을 새 뷰 전에 커밋 ([viewchanger.go:1386](SmartBFT/internal/bft/viewchanger.go#L1386)) | baseline SmartBFT. 변경 없이 반복 호출 |
| 뒤처진 새 리더는 sync 후 뷰 체인지 재시작 | 노트가 "PBFT 표준 처리" 라고 적음 ([00-summary.md:85](SmartBFT_Pipeline/docs/notes/00-summary.md#L85)) |
| 미전달 부모 위에 제안을 잇는 것 ([controller.go:606](SmartBFT/internal/bft/controller.go#L606)) | chained HotStuff 의 부모 연결 제안 (HotStuff). 투표 규칙은 가져오지 않음 |
| 깊이 조절: +1 증가, 절반 감소 ([depthgovernor.go:58](SmartBFT/internal/bft/depthgovernor.go#L58)–[65](SmartBFT/internal/bft/depthgovernor.go#L65)) | AIMD (CJ89). 느린 팔로워에 맞춰 리더의 in-flight 를 줄이는 것은 etcd-raft 의 `Inflights` 와 같은 발상 |
| 배치 크기·타임아웃의 피드백 조절 ([batchtuner.go:370](SmartBFT/internal/bft/batchtuner.go#L370)) | 피드백 제어 기반 PBFT 배칭 조절 (deSa13), 적응 배칭 (FH06). 구체 법칙의 일치 여부는 본문 미확인 |
| EWMA 지연 추정 ([batchtuner.go:76](SmartBFT/internal/bft/batchtuner.go#L76)) | 표준 기법. 특정 출처 미확인 |

문헌에 그대로 있지 않은 것은 8.2 의 네 항목뿐이다.

---

## 적응형 배칭, 적응형 파이프라이닝 선행 연구 (심사자가 인용할 것)

먼저 이 구현의 제어 법칙을 정확히 적는다.

- `DepthGovernor`: 팔로워 지연이 W 이상이면 유효 깊이를 절반으로, W/2 이하이면 +1, 변경 사이에 W 번 이상의 결정을 둔다([depthgovernor.go:52](SmartBFT/internal/bft/depthgovernor.go#L52)–[68](SmartBFT/internal/bft/depthgovernor.go#L68)). 토큰을 덜 돌려주는 방식으로 강제한다([controller.go:951](SmartBFT/internal/bft/controller.go#L951)). 처리량을 목적 함수로 삼지 않는다. 형태는 AIMD 다.
- `BatchTuner`: 배치 수를 1.25 배 올리고 0.75 배 내린다([batchtuner.go:71](SmartBFT/internal/bft/batchtuner.go#L71)–[72](SmartBFT/internal/bft/batchtuner.go#L72)). 즉 증가도 감소도 곱셈인 MIMD 이지 AIMD 가 아니다. 문서나 논문에서 "AIMD" 라고 부르면 틀린 서술이 된다. 채움 비율 임계(0.25/0.75), EWMA 지연 가드(α 0.3, γ 2.0), 요청 나이 가드를 덧붙였다([batchtuner.go:73](SmartBFT/internal/bft/batchtuner.go#L73)–[79](SmartBFT/internal/bft/batchtuner.go#L79)).

심사자가 들이댈 선행 연구는 다음과 같다. 확인 수준을 같이 적는다.

| 선행 연구 | 확인한 내용 | 이 작업에 대한 함의 |
|---|---|---|
| PBFT 구현의 배칭과 congestion window (Chondros11 §2.1 [본문], 1차 출처 PBFT02 는 미확인) | primary 가 미실행 요청 수가 창을 넘으면 pre-prepare 를 미루고, 보낼 때 "as many outstanding request messages as possible" 을 담는다. 창 크기는 "an adjustable parameter" | 창이 차면 배치가 저절로 커지는 부하 연동 배칭은 제어기 없이도 얻어진다. `BatchTuner` 가 이 단순한 방식보다 낫다는 증거가 필요한데, 프로젝트 측정은 정적 배치조차 이기지 못했다 |
| Santos, Schiper (SS12/SS13 [초록]) | 배칭과 파이프라이닝 값을 고르는 분석 모델. LAN 에서는 배칭만으로 대체로 충분하고 WAN 에서는 파이프라이닝으로 보완해야 한다는 결론. 병렬 인스턴스 수를 window size 로 제한 | 기여 3 의 정성적 결론과 같다. W 와 배치 크기를 고르는 모델이 이미 있는데 이 작업에는 모델이 없다 |
| Friedman, Hadad (FH06 [초록]) | 복제 서버를 위한 두 가지 일반 적응 배칭 기법, 하위 통신 프로토콜과 무관 | "적응 배칭" 이라는 문제 설정 자체가 2006 년 것 |
| de Sá, Freitas, Macêdo (deSa13 [초록]) | PBFT 계열의 배칭 파라미터를 피드백 제어 이론에 기반해 동적으로 설정 | BFT 에서의 적응 배칭에 대한 직접 선행 연구. 제어 이론적 근거가 있다는 점에서 이 작업의 휴리스틱보다 강하다. 구체 법칙은 본문 미확인 |
| SBRC 2026 논문 (SBRC26 [초록], 검색 요약) | Fabric 의 블록 크기와 블록 타임아웃을 적응시키는 프레임워크, deSa13 의 방법을 가져옴 | 같은 플랫폼, 같은 문제의 최신 선행 연구. 저자·세부 미확인이므로 투고 전에 직접 읽어야 한다 |
| HotStuff §8.2 [본문] | 대기 중 연산 수에 맞춰 배치 크기를 조절하는 것을 가능한 최적화로 언급 | 아이디어 수준에서는 이미 언급됨 |
| Kauri 선행 원고 §VII [본문] | pipelining stretch 는 정적이고 런타임 적응은 향후 과제 | "적응형 파이프라인 깊이" 는 열린 문제로 명시돼 있었다. 그러나 `DepthGovernor` 는 그 문제(처리량을 최대화하는 깊이 찾기)를 풀지 않는다. 팔로워 지연에 반응하는 흐름 제어일 뿐이다. TOCS 2026 판이 이를 다뤘는지는 미확인 |
| etcd-raft `MaxInflightMsgs`, `Inflights` (문서) | 팔로워별 in-flight 메시지의 sliding window. 가득 차면 더 보내지 않는다 | 느린 팔로워에 맞춰 리더의 송신을 조이는 것은 운영 중인 합의 라이브러리의 기본 기능이다 |
| Chiu, Jain (CJ89 [초록]) | 가법 증가, 승법 감소가 효율과 공정성으로 수렴함을 분석 | AIMD 를 쓴다면 수렴·진동에 대한 분석을 기대한다. 이 작업에는 없다 |

확인하지 못한 후보: 강화학습이나 학습 기반으로 BFT 파라미터나 프로토콜을 런타임에 고르는 계열, Fabric 블록 크기 자동 튜닝 계열의 최근 논문이 여럿 있는 것으로 검색에 잡혔으나(예: arXiv:2509.03367, arXiv:2606.09120) 본문을 열지 않았다. 내용은 **미확인**이다. 저자가 직접 조사해 관련 연구에 넣어야 한다.

적응형 부분에 대한 판정은 분명하다. 선행 연구 대비 새 법칙이 아니고, 프로젝트 자신의 측정이 이득을 보이지 못했다. 적응형 깊이는 Fabric 에서 이득을 보인 셀이 없어 기본 off 이고 목적을 "팔로워 뒤처짐 완화" 로 좁혔다([progress.md:72](SmartBFT_Pipeline/docs/progress.md#L72), [README.md:27](SmartBFT_Pipeline/results/2026-12-03-fabric-first/README.md#L27)). 적응형 배치는 "정적 배치를 이긴다고 주장하지 않는다" 고 스스로 적었다([progress.md:78](SmartBFT_Pipeline/docs/progress.md#L78)). 이 둘을 기여 목록에 넣으면 심사자는 효과 없는 메커니즘을 기여로 포장했다고 본다. 넣는다면 "부정적 결과" 로만 넣어야 한다.

---

## 심사자 관점의 결론

신규성만 놓고 보면 이것은 **공학적 개선이고, 새로운 BFT 프로토콜이 아니다.**

- 합의 규칙(3단계, 정족수, A1/A2/B)은 SmartBFT 와 PBFT 의 것이다. 창, 비순차 커밋, 순차 전달, 순번별 뷰 체인지 증거는 1999 년 PBFT 에 있다. 프로젝트의 코드 주석과 결정 노트가 "PBFT 워터마크 방식" 이라고 적고 있다.
- 병렬성의 형태는 Mir-BFT 의 부분집합(리더 1개)이고, 미전달 부모에 잇는 제안은 chained HotStuff 에, 깊이 모델은 Kauri 와 Santos·Schiper 에 있다.
- 프로토콜 수준에서 선행 연구와 실제로 다른 것은 하나의 뿌리에서 나온 두 규칙이다. 제안 간 해시 의존성 때문에 생긴 pre-prepare 접두사 규칙과, null request 를 쓸 수 없어 택한 접두사 보존·접미사 폐기 뷰 체인지다. 이것은 "제한적 신규성" 이다. 게다가 후자는 PBFT 의 불변식(prepared 된 순번은 버려지지 않는다)을 약화시키며, 버려진 정족수 서명 블록에 대한 논증이 비어 있다. 이 구멍이 메워지지 않으면 이 부분은 기여가 아니라 결함으로 평가된다.
- 적응형 깊이와 적응형 배치는 신규성이 없고 효과도 입증되지 않았다.
- 평가는 단일 호스트 4-orderer netem 이고 다른 프로토콜과의 비교가 없다. 비교표의 다른 열과 같은 급으로 놓일 수 없다.

"PipeBFT 라는 새 프로토콜" 로 투고하면 신규성 부족으로 거절될 가능성이 높다. 살아남을 길은 둘 중 하나다. (1) 기여 1 을 실제 프로토콜 기여로 끌어올린다: 7.4 를 해소하는 규칙, 기계 검증된 안전성, liveness 논증. (2) 프로토콜 신규성을 주장하지 않고 시스템·경험 논문으로 낸다: 해시 체인과 서명 겸용이라는 제약이 PBFT 창의 어느 규칙을 못 쓰게 만드는지, 운영 라이브러리에 되돌려 넣을 때의 의존성 목록, 다중 호스트 실측, 부정적 결과. 현재 자료로는 (2) 가 정직하고, (2) 조차 다중 호스트 평가와 비교 대상 없이는 SCIE 저널 수준에 못 미친다.

---

## 미확인 항목 (투고 전 저자가 직접 확인할 것)

1. PBFT02 (TOCS 2002)의 request batching 절: 병렬 프로토콜 인스턴스 수를 묶는 창과 부하 연동 배칭의 정확한 규칙. 2차 출처(Chondros11)로만 확인했다.
2. Kauri SOSP 2021 판과 TOCS 2026 판의 본문. 특히 저널판이 런타임 깊이 적응을 포함하는지. 이 문서의 Kauri 서술은 arXiv:2103.12112 기준이고, 그 원고가 Kauri 와 같은 시스템이라는 것도 페이지에서 확인되지 않았다.
3. BFT-SMaRt (DSN 2014) 본문: 합의 인스턴스의 순차 실행 여부와 배칭 방식. SmartBFT21 의 간접 서술만 확인했다.
4. Mir-BFT 의 저널 게재 정보, ISS·SBFT·Narwhal·Bullshark·ResilientDB 논문의 게재 학회. arXiv 페이지에 없었다.
5. PBFT99 의 통신 복잡도 표기, 평가 환경, 크래시 복구 서술. §4 만 열었다.
6. deSa13, FH06, SBRC26 의 구체적 제어 법칙. 초록 수준만 확인했다.
7. 7.4 의 "버려진 정족수 서명 블록" 이 Fabric 피어와 orderer sync 경로에서 실제로 수락되는지. 코드 경로를 추적하지 않았고 재현 테스트가 없다. 가설이다.
8. 7.4 끝의 "commit 순서 규칙" 의 정확성과 성능 비용. 추론일 뿐 검증하지 않았다.
9. SmartBFT 에 파이프라이닝을 넣은 다른 공개 작업의 존재 여부. 검색에서 찾지 못했을 뿐이다.
10. 학습 기반 BFT 튜닝, Fabric 블록 크기 자동 튜닝 계열 논문들의 내용.
