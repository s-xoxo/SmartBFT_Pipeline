# feat 9 (fabric) — in-flight 블록 뒤에 블록을 만들고 검증하기

- 저장소: `s-xoxo/fabric` (upstream `hyperledger/fabric` 에는 올리지 않음, PR 없음)
- 브랜치: `feat/smartbft-pipeline` (base `main` = `98dc3b24ff`, 태그 `baseline`)
- 커밋
  - `5275b30ac3` deps: use the s-xoxo/SmartBFT fork with consensus pipelining (`go.mod` replace → `github.com/s-xoxo/SmartBFT v1.0.3-0.20261203122507-f6903d8cb208`, vendor)
  - `686bc74d81` orderer/smartbft: build and verify blocks that follow in-flight blocks
  - `528d5ed991` deps: move the s-xoxo/SmartBFT fork to the adaptive depth merge (replace → `v1.0.3-0.20261203132528-3985d7750289`, vendor)
  - `69dccf947a` orderer/smartbft: add the AdaptiveDepth option
  - `710084e762` deps: move the s-xoxo/SmartBFT fork to the adaptive batch pipeline fix (replace → `v1.0.3-0.20261204041558-e9bb140a67af`, vendor)
- 측정 전용 브랜치: `exp/w1-resend` (`e5e6e72a04`, 병합 대상 아님) — 아래 "W=1 + 재전송" 참고
- 선행: SmartBFT PR #10 (`api.PipelineBarrier`), PR #11 (`api.PipelineAssembler`, `api.PipelineVerifier`), PR #12 (`Configuration.AdaptiveDepth`), PR #13 (adaptive batch 튜너의 W>1 수정, Fabric 코드 변경 없음)

## 무엇을

SmartBFT 가 W>1 에서 타입 단언으로 찾는 세 선택 인터페이스를 Fabric 의 `Assembler`·`Verifier` 가 구현한다.

| 인터페이스 | 구현 | 내용 |
|---|---|---|
| `api.PipelineAssembler` | `Assembler.AssembleProposalAfter(metadata, requests, prev)` | 원장의 마지막 블록 대신 **아직 전달되지 않은 직전 제안 `prev`** 의 헤더로 `Number = prev.Number+1`, `PreviousHash = hash(prev.Header)` 블록을 만든다 |
| `api.PipelineVerifier` | `Verifier.VerifyProposalAfter(proposal, prev)` | 같은 기준으로 해시 체인·번호·last-config 를 검증한다 |
| `api.PipelineBarrier` | `Verifier.IsBarrier(proposal)` | config 블록이면 true. 라이브러리가 config 블록을 단독으로 결정한다(feat 7) |

기존 `AssembleProposal`·`VerifyProposal` 은 본문을 공통 함수(`assemble`, `verifyBlock`)로 옮겼을 뿐 동작이 같다. 기존 단위 테스트(`TestAssembler`, `TestVerifier*`)는 수정 없이 통과한다.

## last-config 를 prev 에서 구하는 이유

블록 메타데이터의 last-config 인덱스는 기존 경로에서 `RuntimeConfig.LastConfigBlock` (원장 기준)에서 온다. in-flight 블록 뒤의 블록은 원장이 아직 그 지점에 없으므로 `headerAndLastConfigOf(prev)` 로 구한다.

- `prev` 가 config 블록이면 `prev.Number`
- 아니면 `prev` 의 메타데이터가 가리키는 인덱스

실제로는 config 블록이 barrier 라서 "config 블록 바로 뒤 블록" 은 항상 config 블록이 전달된 뒤 기존 경로(`AssembleProposal`)로 만들어진다. 첫 번째 가지는 라이브러리 쪽 barrier 규칙에 기대지 않기 위한 방어다.

블록 번호 검사(`block.Number == prev.Number+1`)는 After 경로에만 있다. 기존 경로는 해시 체인 검사만 하며 그대로 두었다(baseline 동작 유지).

## 깊이 옵션을 노드 로컬 설정으로 둔 이유

`PipelineDepthMax`, `AdaptiveBatch`, `AdaptiveDepth` 는 채널 설정(`ConsensusType.Metadata` 의 `smartbft.Options`)에 없다. 채널 설정에 넣으려면 `fabric-protos` 의 proto 를 바꿔야 하고 그 변경은 포크 밖 저장소 세 곳(`fabric-protos`, `fabric-protos-go-apiv2`, `fabric-config`)에 걸친다. 연구 범위에서는 `orderer.yaml` 의 `Consensus` 절에 둔다.

```yaml
Consensus:
  PipelineDepthMax: 1      # 0, 1 = 기존 동작
  AdaptiveBatch: false
  AdaptiveDepth: false     # 깊이 2 이상에서만 의미가 있다
```

환경 변수 `ORDERER_CONSENSUS_PIPELINEDEPTHMAX`, `ORDERER_CONSENSUS_ADAPTIVEBATCH`, `ORDERER_CONSENSUS_ADAPTIVEDEPTH` 로 덮어쓸 수 있다. 채널의 모든 consenter 에 같은 값을 줘야 한다.

채널 설정은 실행 중에 바뀔 수 있고 깊이 옵션의 유효성은 채널 설정에 달려 있다(W>1 은 리더 순환 off, `W × RequestBatchMaxCount ≤ RequestPoolSize`). 그래서 `PipelineConfig.Apply` 는 조합이 유효하지 않으면 경고를 남기고 옵션을 적용하지 않는다. 노드는 깊이 1 로 계속 돈다. 패닉이나 기동 실패를 고르지 않은 이유는 채널 설정 변경 하나로 오더러가 죽는 경로를 만들지 않기 위해서다. 한계: 노드마다 다른 값을 주면 리더만 W>1 로 동작하고 팔로워는 수용 창이 1 이라 뒤 시퀀스를 버린다. 운영 규칙으로만 막는다.

## 테스트

- 단위 `pipeline_test.go`: After 경로 조립·검증, 번호 불일치·해시 불일치·last-config 불일치 거부, barrier 판정, `PipelineConfig.Apply` 의 적용·무시.
- 네트워크 `TestPipelinedTxPropagation` (`chain_test.go`): 4 노드, 깊이 4, 배치 1, 트랜잭션 20개 버스트 → 모든 노드의 높이·번호·`PreviousHash`·헤더 일치 확인 → 전체 재시작 → 두 번째 버스트 후 높이 41 에서 같은 확인. 1.7~1.9 s.
- 대조(임시 출력, 커밋에는 없음): 40 블록 중 38 블록이 `AssembleProposalAfter` 로 만들어졌고 `VerifyProposalAfter` 는 152회 불렸다. 테스트가 새 경로를 실제로 지난다는 근거다.

```
go test ./orderer/consensus/smartbft/...            ok 104.060s
go test -race ./orderer/consensus/smartbft/...      ok 137.268s (DATA RACE 0)
```

vendor 를 올릴 때마다 같은 패키지를 다시 돌렸다: `69dccf947a` 에서 `go test ./orderer/consensus/smartbft/ -count=1` ok 105.800s, `710084e762` 에서 ok 103.506s.

실행하지 않은 것: `integration/smartbft` ginkgo 스위트. 대신 Docker 네트워크 측정([results/2026-12-03-fabric-first](../../results/2026-12-03-fabric-first/README.md))이 실제 orderer 바이너리 4개와 peer 로 같은 경로를 지난다.

## 측정용 빌드 세 가지

| 이미지 | Fabric | SmartBFT |
|---|---|---|
| `pipebft/orderer:base` | `main` 98dc3b24ff | vendored upstream v1.0.2 |
| `pipebft/orderer:pipe` | 1차 측정: `feat/smartbft-pipeline` 686bc74d81. 2차 측정: 69dccf947a. 튜너 수정 뒤 재측정(`-fix` 셀, `batch100-load400-w4-2`, `slow-follower-w4-3`): 710084e762 | 1차: 포크 f6903d8c. 2차: 포크 3985d775. 재측정: 포크 e9bb140a |
| `pipebft/orderer:exp` | `exp/w1-resend` e5e6e72a04 | 포크 f6903d8c + 한 줄 |

**"W=1 + 재전송"**: 포크의 pre-prepare 재전송은 깊이 1 에서 꺼져 있다(W=1 동일성). 리더 크래시 복구 차이가 파이프라이닝 때문인지 재전송 때문인지 가르려면 깊이 1 에서 재전송만 켠 빌드가 필요해서 vendored `internal/bft/view.go` 의 조건에서 `v.depth() > 1` 만 뺐다.

```diff
-	if v.resendTick == nil && v.depth() > 1 && v.SelfID == v.LeaderID && v.PrePrepareResendInterval > 0 {
+	if v.resendTick == nil && v.SelfID == v.LeaderID && v.PrePrepareResendInterval > 0 { // exp: also at depth one
```

## 플래그

`Consensus.PipelineDepthMax`, `Consensus.AdaptiveBatch`, `Consensus.AdaptiveDepth` (orderer.yaml). 기본값 1, false, false 이면 SmartBFT 에 넘기는 설정이 baseline 과 같다.
