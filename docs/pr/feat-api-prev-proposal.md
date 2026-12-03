# feat/api-prev-proposal — 조립기와 검증기에 직전 제안을 알려 준다

- 브랜치: `feat/api-prev-proposal` (base `main` = `fdfc1d56`, PR #10 포함)
- 커밋 2개:
  - `controller: reserve only the requests of the proposal` (`d26a16cf`)
  - `pipeline: tell the assembler and the verifier the previous proposal` (`b321cb2d`)
- 배경: 파이프라인에서는 순번 n+1 의 제안이 n 의 전달 전에 조립되고 검증된다. 제안을 직전 제안에서 유도하는 애플리케이션(이전 블록 해시를 헤더에 넣는 원장)은 "마지막으로 전달한 제안"을 쓰므로 틀린 제안에 연결한다. Fabric 의 조립기와 검증기가 그렇다(`docs/notes/fabric-verifier.md`).

## 커밋 A: 예약 수정

feat 4 가 넣은 요청 예약은 조립 전에 `NextBatch` 전체를 예약했고 깊이 1 에서도 실행됐다. 조립기가 배치의 일부만 제안에 넣으면 나머지는 예약된 채 영구히 남는다. 대조군(`results/2026-12-03-reservation-control/`)에서 깊이 1 과 2 모두 3 건 중 1 건만 전달되고 60 초 안에 회복하지 못했다. 리더는 자기 자신을 고발하지 않고 팔로워는 그 요청을 갖고 있지 않아 뷰 체인지도 일어나지 않는다.

수정: 조립 뒤에, 제안에 들어간 요청(`Verifier.RequestsFromProposal`)만, 깊이가 1 보다 클 때만 예약한다. **깊이 1 의 동작이 baseline 과 다시 같아진다.**

이 수정이 이 PR 에 있는 이유: Fabric 조립기는 config 트랜잭션을 블록 하나에 혼자 넣으려고 배치를 자른다. feat 9 의 전제 조건이다.

## 커밋 B: 선택 확장 인터페이스

```go
// pkg/api
type PipelineAssembler interface {
	AssembleProposalAfter(metadata []byte, requests [][]byte, prev bft.Proposal) bft.Proposal
}
type PipelineVerifier interface {
	VerifyProposalAfter(proposal, prev bft.Proposal) ([]bft.RequestInfo, error)
}
```

기존 `Consensus.Assembler` 와 `Consensus.Verifier` 에 대한 타입 단언으로 찾는다. 구현하지 않은 애플리케이션과 깊이 1 은 기존 메서드만 불린다.

- 리더(`Controller.assemble`): 뷰에 마지막 제안을 묻는다(`Proposer.LastProposal`). 뷰가 마지막으로 제안한 것, 아직 없으면 뷰가 시작할 때 갖고 있던 in-flight 제안 중 가장 높은 것(WAL 복원 또는 뷰 체인지가 넘겨준 것)이다. 있으면 `AssembleProposalAfter`, 없으면 기존 방식. 전달된 뒤에도 지우지 않는다. 토큰이 W 개라 제안 고루틴이 직전 전달이 끝나기 전에 돌 수 있고, 전달이 끝난 뒤에는 조립기가 스스로 찾았을 값과 같기 때문이다.
- 뷰(`View.applicationVerify`): 가장 낮은 미전달 순번은 기존 방식(직전 순번의 전달이 끝났다). 그 위 순번은 바로 아래 슬롯의 제안을 `prev` 로 준다. 접두사 규칙(D2)이 그 제안이 먼저 검증됐음을 보장한다.
- `Proposer` 인터페이스는 파이프라인 질문 셋(`RestoredCount`, `BarrierRestored`, `LastProposal`)을 `PipelineView` 로 묶어 내장한다(린터 interfacebloat 한도 10).

## 안전성

메시지 형식과 WAL 레코드는 바뀌지 않는다. 합의 규칙(언제 투표하는가)도 그대로다. 바뀌는 것은 애플리케이션 콜백에 넘기는 인자뿐이다. 복원된 제안은 다시 검증하지 않고 뷰 체인저는 변경이 없다.

## 대조군

`results/2026-12-03-chained-control/`: 체인 애플리케이션에서 확장을 숨기면 리더가 in-flight 제안 넷에 같은 헤더를 준다. 팔로워는 순번 1 을 전달하기 전에 검증한 제안은 수락하고 전달한 뒤에 검증한 제안은 거부한다. 수락한 쪽은 끊긴 체인을 전달하다 panic 한다.

## W=1 동일성

깊이 1 이면 `assemble` 과 `applicationVerify` 가 기존 메서드로 바로 가고 예약도 하지 않는다. `TestViewDepthOneNeverVerifiesAfter`, `TestProposerAssemblesAfterLastProposal`(depth 1), `TestProposerReservesTheProposalNotTheBatch`(depth 1), `TestPipelineChainedProposals/depth_1`(After 호출 0), `TestMessageHistogramMatchesBaseline` 통과.

## 테스트

- 단위: `TestProposerReservesTheProposalNotTheBatch`, `TestViewVerifiesAfterPreviousProposal`, `TestViewDepthOneNeverVerifiesAfter`, `TestViewLastProposal`(제안, WAL 복원, 뷰 체인지 인계), `TestProposerAssemblesAfterLastProposal`.
- 통합: `TestAssemblerCutsBatch`(깊이 1, 2), `TestPipelineChainedProposals`(깊이 1, 4), `TestPipelineChainedLeaderRestart`(리더가 in-flight 둘을 WAL 에서 복원한 뒤 이어서 제안), `TestPipelineChainedViewChange`(준비만 된 셋을 새 뷰가 결정하고 새 리더가 체인을 잇는다).

## 게이트

```
go build ./... && go vet ./...                      ok
golangci-lint run ./...                              0 issues
mockery 재생성                                        drift 없음
go test -count 1 -race ./...                         ok
go test ./test/ -count=1                             ok 243.608s
go test -race ./test/ -count=1                       ok 249.060s (DATA RACE 0)
```

## 플래그

`PipelineDepthMax` 와 선택 인터페이스 `api.PipelineAssembler`, `api.PipelineVerifier`. 깊이 1(기본)이거나 구현하지 않으면 변경 없음. 예약 수정은 깊이 1 을 baseline 동작으로 되돌린다.

## 참고

설계 `docs/notes/design-api-prev-proposal.md`, Fabric 분석 `docs/notes/fabric-verifier.md`, 선택 근거 `docs/notes/decisions-2026-12-03.md` 6, 7번, 대조군 `results/2026-12-03-reservation-control/`, `results/2026-12-03-chained-control/`.
