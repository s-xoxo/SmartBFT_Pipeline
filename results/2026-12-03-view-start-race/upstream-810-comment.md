I hit this with a third way of getting into the view late, one that needs no heartbeat timing and no race detector: a follower whose WAL append is slow.

**Setup.** 4 nodes, the leader of view 0 is disconnected, so the three nodes left are exactly a quorum and the leader of view 1 needs the votes of both followers. One follower (node 4) takes 200 ms per `WAL.Append`, as a disk that is slow to sync would. One request is submitted to the three live nodes.

**What happens** (upstream main 46d5d10f, node 4's log):

| time | event on node 4 |
|---|---|
| 16.867 | NewView for view 1 arrives; the view changer starts appending its new view record |
| 16.888 | pre-prepare `view 1 seq 1` from the leader (node 2) arrives, and the prepare of node 2 |
| 16.893 | prepare of node 3 arrives |
| 17.073 | the WAL record is appended |
| 17.074 | `ViewChanged, the new view is 1`, `Starting view with number 1` |

The pre-prepare and both prepares arrived about 190 ms before the controller started view 1. They were routed to the stopped view 0 and dropped. The leader does not send the pre-prepare again, node 4 never prepares, and with only three nodes alive view 1 cannot reach a quorum. The request is decided only after two more view changes (views 2 and 3 start at about +3 s and +6 s); it was delivered 9.4 s after it was submitted, where a single view change takes about 3 s.

The same test fails the same way on 32a628d6 (delivered after 9.2 s, node 2 started views 1, 2 and 3), so this is not new.

It may also be what makes leader failover slow outside the tests. With 4 processes over TCP on one machine, a 50 ms round trip delay, `RequestForwardTimeout` 500 ms and `RequestComplainTimeout` 2 s, I killed the leader under load three times on main: once the next decision came 30.6 s after the kill, after 4 view changes, and twice there was no decision in the 35 s I measured, with 5 and 6 views started. I expected one view change. Those runs logged warnings only, so I can't show the dropped message there, and three runs is not much; take it as a pointer, not a measurement.

I found this while looking at restarts and failover, as with #752. The cause is different (there a stale proposal restored from the WAL, here a message dropped between two views), but the symptom is alike: a node misses a sequence it should have voted on.

**Reproduction.** Drop this into `test/` and run `go test ./test/ -run TestFirstProposalOfNewViewReachesSlowFollower -count=1`. It fails on main with `the request should be decided in view 1, but node 2 started [... view 1 ... view 2 ... view 3]`.

<details>
<summary>new_view_first_proposal_test.go</summary>

```go
// Copyright IBM Corp. All Rights Reserved.
//
// SPDX-License-Identifier: Apache-2.0
//

package test

import (
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/hyperledger/SmartBFT/pkg/api"
	"github.com/stretchr/testify/require"
	"go.uber.org/zap"
	"go.uber.org/zap/zapcore"
)

// slowWAL takes a while to append a record, as a disk that is slow to sync does.
type slowWAL struct {
	api.WriteAheadLog
	delay time.Duration
}

func (w *slowWAL) Append(entry []byte, truncateTo bool) error {
	time.Sleep(w.delay)
	return w.WriteAheadLog.Append(entry, truncateTo)
}

// TestFirstProposalOfNewViewReachesSlowFollower makes sure that the first proposal of a new view is decided in that
// view when one of the followers starts the view a little later than the leader.
// With 4 nodes and the leader of view 0 gone, the three nodes left are exactly a quorum, so the leader of view 1
// needs the votes of both followers. Node 4 writes its new view record slowly, and the leader's pre-prepare, which
// follows the new view message at once, arrives while node 4 is still in between the two views.
func TestFirstProposalOfNewViewReachesSlowFollower(t *testing.T) {
	t.Parallel()
	network := NewNetwork()
	defer network.Shutdown()

	testDir := t.TempDir()

	var lock sync.Mutex
	var viewsStarted []string // the views that node 2 started

	numberOfNodes := 4
	nodes := make([]*App, 0, numberOfNodes)
	for i := 1; i <= numberOfNodes; i++ {
		n := newNode(uint64(i), network, t.Name(), testDir, false, 0)
		nodes = append(nodes, n)
	}
	nodes[1].Consensus.Logger = nodes[1].logger.Desugar().WithOptions(zap.Hooks(func(entry zapcore.Entry) error {
		if strings.Contains(entry.Message, "Starting view with number") {
			lock.Lock()
			viewsStarted = append(viewsStarted, entry.Message)
			lock.Unlock()
		}
		return nil
	})).Sugar()
	nodes[3].Consensus.WAL = &slowWAL{WriteAheadLog: nodes[3].Consensus.WAL, delay: 200 * time.Millisecond}
	startNodes(nodes, network)

	nodes[0].Disconnect() // the leader of view 0 goes away
	lock.Lock()
	viewsStarted = nil
	lock.Unlock()

	start := time.Now()
	for i := 1; i < numberOfNodes; i++ {
		nodes[i].Submit(Request{ID: "1", ClientID: "alice"})
	}
	for i := 1; i < numberOfNodes; i++ {
		select {
		case <-nodes[i].Delivered:
		case <-time.After(3 * time.Minute):
			t.Fatalf("node %d didn't deliver the request", i+1)
		}
	}
	t.Logf("the request was delivered %s after it was submitted", time.Since(start))

	lock.Lock()
	defer lock.Unlock()
	require.Len(t, viewsStarted, 1, "the request should be decided in view 1, but node 2 started %v", viewsStarted)
}
```

</details>

**Possible fixes**, as suggestions:

- Keep the messages of the next view and hand them to it when it starts, as proposed above. This covers all three ways of entering late.
- Or let the leader send the first pre-prepare of a view again (with its prepare) until it sees a quorum of prepares. That is smaller, but it covers only the first proposal, and the prepares of the other followers are still lost on the late node.
