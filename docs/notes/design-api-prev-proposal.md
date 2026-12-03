# design — `feat/api-prev-proposal` (브랜치 8) 설계

- 날짜: 2026-12-03
- 대상 커밋: SmartBFT 포크 main, `feat/config-barrier` 병합 직후
- 선행 노트: [fabric-verifier](fabric-verifier.md) "직전 제안을 Verifier/Assembler 에 전달하는 방식" · [design-config-barrier](design-config-barrier.md)
- 플래그: `PipelineDepthMax` > 1 이고 애플리케이션의 `Assembler` / `Verifier` 가 선택 인터페이스를 구현할 때만. W=1 이면 호출되지 않는다.

## 1. 문제

Fabric 의 블록은 직전 블록에 연결된다 (`Number = prev+1`, `PreviousHash = hash(prev.Header)`). 지금 Fabric 의 `Assembler` 와 `Verifier` 는 "직전 블록 = 마지막으로 커밋된 블록" (`rtc.LastBlock`, `rtc.LastCommittedBlockHash`) 이라고 가정한다. W>1 에서는 n 이 전달되기 전에 n+1 을 조립, 검증하므로 이 가정이 깨진다. 그대로 두면 리더는 n 과 같은 번호의 블록을 또 만들고, 팔로워는 n+1 의 PreviousHash 를 n−1 과 비교해 거부한다.

## 2. 인터페이스: 기존 의존성의 선택 확장

```go
// pkg/api
type PipelineAssembler interface {
	AssembleProposalAfter(metadata []byte, requests [][]byte, prev bft.Proposal) bft.Proposal
}
type PipelineVerifier interface {
	VerifyProposalAfter(proposal, prev bft.Proposal) ([]bft.RequestInfo, error)
}
```

- `Consensus.Assembler` / `Consensus.Verifier` 가 이 인터페이스도 구현하면 라이브러리가 타입 단언으로 찾아 쓴다. 새 필드 없음. 구현하지 않은 애플리케이션 (라이브러리 테스트 앱의 기본 모드, 목) 은 지금과 같다.
- `prev` 는 같은 뷰에서 바로 아래 시퀀스의 제안. 전달 여부와 무관하다. 애플리케이션은 `prev` 만으로 연결 정보를 계산하고 자기 상태 (마지막 커밋 블록) 를 보지 않는다. 그래서 애플리케이션은 "추정 헤드" 를 따로 추적하지 않고, 뷰 체인지나 sync 때 리셋할 상태도 없다.
- 배리어 (`PipelineBarrier`) 는 별도 필드, 이쪽은 타입 단언인 이유: 배리어는 새 개념이고, 이쪽은 기존 메서드의 변형이라 같은 구현체에 붙는 것이 자연스럽다. 대조 실험은 메서드를 가리는 래퍼로 한다.

## 3. 언제 어느 쪽을 부르는가

| 위치 | 조건 | 호출 |
|---|---|---|
| 리더 `Controller.propose` | W>1, 구현 있음, 이 뷰가 이미 제안했거나 복원한 제안이 있음 (`view.LastProposal() != nil`) | `AssembleProposalAfter(md, batch, *last)` |
| 리더, 그 외 (뷰의 첫 제안, W=1) | | `AssembleProposal(md, batch)` |
| 모든 노드 `View.verifyProposal` | W>1, 구현 있음, `seq > low` | `VerifyProposalAfter(p, 슬롯[seq−1].proposal)` |
| 모든 노드, `seq == low` 또는 W=1 | | `VerifyProposal(p)` |

근거:

- 리더는 직전 제안이 이미 전달됐더라도 `After` 를 쓴다. `advanceLow` 가 `Decide` (애플리케이션 전달) 보다 먼저라, "창이 비었다" 로 판정하면 애플리케이션이 아직 n 을 반영하지 않은 순간에 일반 경로를 탈 수 있다. `prev` 에서 계산하면 이 경합이 없다.
- 뷰의 첫 제안은 일반 경로. 뷰가 시작될 때는 이전에 결정된 것이 전부 전달된 뒤다 (뷰 체인지의 in-flight 커밋, sync 포함).
- 팔로워의 `seq == low` 는 일반 경로. 뷰 고루틴은 `Decide` 가 전달을 마칠 때까지 막히므로 low 를 처리하는 시점에 애플리케이션 상태는 low−1 이다. `seq > low` 면 접두사 규칙 (D2) 때문에 슬롯 seq−1 은 이미 처리되어 제안을 갖고 있다.
- 배리어 (feat 7) 가 있으므로 `After` 경로의 `prev` 는 배리어가 아니다. 배리어 위는 배리어 전달 뒤에만 처리되고 그때는 `seq == low` 다. LastConfig 와 검증 시퀀스는 따라서 일반 경로와 같은 값을 본다.
- 뷰 체인저의 in-flight 뷰는 접두사를 하나씩 커밋, 전달하므로 항상 `seq == low`. 변경 없음.
- WAL 에서 복원된 제안은 재검증하지 않는다 (기존과 같음). 리더는 복원된 최고 시퀀스를 `LastProposal` 로 삼는다.

## 4. 함께 고치는 것: 예약 범위

`Controller.propose` 는 `NextBatch` 가 준 요청 전부를 예약한 뒤 조립했다 (feat 4). 조립기가 배치의 일부만 제안에 넣는 경우 (Fabric `singleConfigTxOrSeveralNonConfigTx`: 설정 tx 앞에서 배치를 자른다) 남은 요청은 예약된 채로 다음 뷰까지 다시 배치되지 않는다. W=1 에서도 일어나는, 기준선에 없던 동작이다. 라이브러리 테스트 앱은 항상 전부 넣으므로 드러나지 않았다.

수정:

- W=1: 예약하지 않는다. 토큰이 하나라 다음 배치는 직전 결정이 풀에서 지워진 뒤에만 만들어진다. 기준선과 같은 풀 동작으로 돌아간다.
- W>1: 조립 뒤 `Verifier.RequestsFromProposal(proposal)` 이 돌려준 요청만 예약한다.

## 5. 테스트

- 단위: 뷰가 `seq > low` 에서 `After` 를 바로 아래 제안과 함께 부르고 `seq == low` 에서 일반 경로를 부름. 컨트롤러가 두 번째 제안부터 `After` 를 부르고 `LastProposal` 을 넘김. W=1 에서 `After` 호출 0, 예약 0. 조립기가 배치를 자르면 넣은 요청만 예약됨.
- 통합 (테스트 앱 체인 모드: 헤더 = 직전 제안의 해시, 검증기는 직전과 대조): W=4 에서 전 요청 전달, 체인 연결 확인, 거부 0, 뷰 체인지 0. 중간에 노드 재시작과 리더 교체 포함.
- 통합: 배치를 자르는 조립기로 W=1, W=3 에서 남은 요청이 뷰 체인지 없이 다음 제안으로 전달됨.
- 대조 (1 회, 커밋하지 않음): `After` 를 가린 체인 모드 앱은 W>1 에서 거부가 난다.
