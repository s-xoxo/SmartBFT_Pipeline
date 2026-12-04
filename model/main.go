// Command model explores every schedule of an abstract model of the pipelined SmartBFT protocol, within small
// bounds, and reports whether two proposals can gather the commit signatures of a quorum for one sequence.
//
// The model has four nodes, one of them Byzantine, a window of W sequences and the views 0..V. It covers the
// three-phase protocol of a view, the view change (view data, the prefix rule of CheckInFlightPrefix, the commit
// of the carried proposals), the catch-up of a node by a decision that holds a quorum of signatures (a sync) and
// the restart of its view with the same number that follows. It does not cover the WAL, a crash, a node that
// gives up a view change and returns to its view, reconfiguration or leader rotation.
package main

import (
	"crypto/sha256"
	"flag"
	"fmt"
	"os"
	"unsafe"
)

const (
	nodes   = 4
	quorum  = 3
	maxSeq  = 2 // the sequences are 1..maxSeq
	maxView = 2
	garbage = 7 // a proposal no leader proposed, which only the Byzantine node reports
)

// A value names a proposal: 1+2v is what the leader of view v proposes, 2+2v what a Byzantine leader of view v
// proposes besides it, or a correct leader whose view restarted without what it had in flight. 0 is no proposal.
func viewOf(val int8) int8 {
	if val == 0 || val == garbage {
		return -1
	}
	return (val - 1) / 2
}

type entry struct {
	Val  int8
	Prep bool
}

// node is the state of a correct node.
type node struct {
	View   int8 // the view it runs, or ran last
	Target int8 // the view it is changing to; 0 when it is not changing
	D      int8 // it delivered the sequences 1..D
	Del    [maxSeq]int8
	Ent    [maxSeq]entry // its proposals in flight, by sequence
	Slot   [maxSeq]bool  // its view holds the proposal of the sequence, and accepts no other
	// The new view message it accepted: it commits the carried proposals, then starts the view.
	Carrying bool
	CBase    int8
	CLen     int8
	CPrefix  [maxSeq]int8
}

type viewData struct {
	Sent bool
	D    int8
	Ent  [maxSeq]entry
}

type newView struct {
	Sent      bool
	Base, Len int8
	Prefix    [maxSeq]int8
}

type state struct {
	Nodes [nodes]node
	PP    [maxView + 1][maxSeq]uint8 // bit 0, 1: the correct leader of the view proposed its first, second value
	Prep  [nodes][maxSeq]uint8       // bit val: the node sent a prepare of val
	Com   [nodes][maxSeq]uint8       // bit val: the node signed a commit of val
	VD    [nodes][maxView + 1]viewData
	NV    [maxView + 1]newView // the new view message of a correct leader, or of a Byzantine one that sends only one
}

type fingerprint [16]byte

// fingerprintOf hashes a state; its fields are single bytes, so that it has no padding.
func fingerprintOf(s *state) (f fingerprint) {
	sum := sha256.Sum256(unsafe.Slice((*byte)(unsafe.Pointer(s)), unsafe.Sizeof(*s)))
	copy(f[:], sum[:])
	return f
}

type config struct {
	w, views int8
	byz      int
	r1       bool // a commit is signed only once the lower sequences of the window are prepared
	evidence bool // a node that commits a carried proposal records it as prepared
	keep     bool // a view that restarts with the same number keeps what the node has in flight
	restart  bool // a view may restart with the same number at any time, not only after a catch-up
	oneNV    bool // a Byzantine leader sends the same new view message to every node
}

// keeps tells whether a view that restarts with the same number takes over what the node has in flight: the
// fix applies to a depth above one only.
func (c config) keeps() bool { return c.keep && c.w > 1 }

// restartView is what a view that restarts with the same number does to the node, unless it keeps what is in
// flight: the view holds no proposal, and what was in flight above its first sequence is forgotten.
func restartView(n *node) {
	n.Slot = [maxSeq]bool{}
	for k := n.D + 2; k <= maxSeq; k++ {
		n.Ent[k-1] = entry{}
	}
}

func leader(view int8) int { return int(view) % nodes }

func (c config) changing(n *node) bool { return n.Target > n.View }

// votes counts the nodes other than self that sent val for seq; the Byzantine node sends whatever is needed.
func (c config) votes(sent *[nodes][maxSeq]uint8, self int, seq, val int8) int {
	count := 0
	for j := 0; j < nodes; j++ {
		if j == self {
			continue
		}
		if j == c.byz || sent[j][seq-1]&(1<<uint(val)) != 0 {
			count++
		}
	}
	return count
}

// certified tells whether val holds the commit signatures of a quorum for seq, the Byzantine node's included.
func (c config) certified(s *state, seq, val int8) bool {
	return c.votes(&s.Com, -1, seq, val) >= quorum
}

func (c config) certifiedValues(s *state, seq int8) []int8 {
	var vals []int8
	for val := int8(1); val < garbage; val++ {
		if c.certified(s, seq, val) {
			vals = append(vals, val)
		}
	}
	return vals
}

// proposed tells whether a pre-prepare of val for seq exists.
func (c config) proposed(s *state, seq, val int8) bool {
	v := viewOf(val)
	if v < 0 || v > c.views {
		return false
	}
	if leader(v) == c.byz {
		return true
	}
	return s.PP[v][seq-1]&(1<<uint(val-1-2*v)) != 0
}

// lowerAre tells whether the node's view holds a proposal for every sequence of its window below seq (prepared,
// when prepared is set).
func lowerAre(n *node, seq int8, prepared bool) bool {
	for k := n.D + 1; k < seq; k++ {
		if !n.Slot[k-1] || (prepared && !n.Ent[k-1].Prep) {
			return false
		}
	}
	return true
}

// checkPrefix is CheckInFlightPrefix over the given view data messages.
func (c config) checkPrefix(vds []viewData) (ok bool, nv newView) {
	for _, vd := range vds {
		if vd.D > nv.Base {
			nv.Base = vd.D
		}
	}
	for seq := nv.Base + 1; seq <= nv.Base+c.w && seq <= maxSeq; seq++ {
		type possible struct {
			val                     int8
			noArgument, preprepared int
		}
		var candidates []possible
		noInFlight := 0
		for _, vd := range vds {
			e := vd.Ent[seq-1]
			if e.Val == 0 || !e.Prep {
				noInFlight++
				continue
			}
			known := false
			for _, p := range candidates {
				known = known || p.val == e.Val
			}
			if !known {
				candidates = append(candidates, possible{val: e.Val})
			}
		}
		agreed := int8(0)
		for _, p := range candidates {
			for _, vd := range vds {
				e := vd.Ent[seq-1]
				if e.Val == 0 {
					p.noArgument++
				} else if e.Val == p.val {
					p.noArgument++
					p.preprepared++
				}
			}
			if p.preprepared >= quorum-nodes+quorum && p.noArgument >= quorum { // f+1 and a quorum
				agreed = p.val
				break
			}
		}
		if agreed != 0 {
			nv.Prefix[seq-1] = agreed
			nv.Len++
			continue
		}
		if noInFlight >= quorum {
			return true, nv
		}
		return false, nv
	}
	return true, nv
}

// byzantineViewData lists what the Byzantine node may report for a change to the target view.
func (c config) byzantineViewData(s *state, target int8) []viewData {
	bases := []int8{0}
	for seq := int8(1); seq <= maxSeq; seq++ {
		if len(c.certifiedValues(s, seq)) > 0 { // a last decision must carry a quorum of signatures
			bases = append(bases, seq)
		}
	}
	var all []viewData
	for _, base := range bases {
		partial := []viewData{{Sent: true, D: base}}
		for seq := base + 1; seq <= maxSeq && seq <= base+c.w; seq++ {
			options := []entry{{}, {garbage, false}, {garbage, true}}
			for val := int8(1); val < garbage; val++ {
				if viewOf(val) < target && c.proposed(s, seq, val) {
					options = append(options, entry{val, false}, entry{val, true})
				}
			}
			var next []viewData
			for _, vd := range partial {
				for _, o := range options {
					vd.Ent[seq-1] = o
					next = append(next, vd)
				}
			}
			partial = next
		}
		all = append(all, partial...)
	}
	return all
}

// newViews lists the outcomes of the new view messages that can be built for the target view from the view
// data sent so far: any quorum of them, with any view data of the Byzantine node.
func (c config) newViews(s *state, target int8, mustHave int) []newView {
	seen := map[newView]bool{}
	var outcomes []newView
	var byz []viewData
	for mask := 0; mask < 1<<nodes; mask++ {
		size, valid := 0, true
		var vds []viewData
		for j := 0; j < nodes; j++ {
			if mask&(1<<j) == 0 {
				continue
			}
			size++
			if j == c.byz {
				continue
			}
			if !s.VD[j][target].Sent {
				valid = false
			}
			vds = append(vds, s.VD[j][target])
		}
		if !valid || size < quorum || (mustHave >= 0 && mask&(1<<mustHave) == 0) {
			continue
		}
		try := func(vds []viewData) {
			if ok, nv := c.checkPrefix(vds); ok {
				nv.Sent = true
				if !seen[nv] {
					seen[nv] = true
					outcomes = append(outcomes, nv)
				}
			}
		}
		if mask&(1<<c.byz) == 0 {
			try(vds)
			continue
		}
		if byz == nil {
			byz = c.byzantineViewData(s, target)
		}
		for _, b := range byz {
			try(append(vds[:len(vds):len(vds)], b))
		}
	}
	return outcomes
}

type step struct {
	label string
	next  state
}

func (c config) deliver(n *node, seq, val int8) {
	n.Del[seq-1] = val
	n.D = seq
	n.Ent[seq-1] = entry{}
	n.Slot[seq-1] = false
}

// successors lists every step a correct node can take.
func (c config) successors(s *state) []step {
	var steps []step
	add := func(next state, format string, args ...interface{}) {
		steps = append(steps, step{fmt.Sprintf(format, args...), next})
	}
	for i := 0; i < nodes; i++ {
		if i == c.byz {
			continue
		}
		n := &s.Nodes[i]
		view := n.View

		if !c.changing(n) {
			// The leader proposes its value for the next sequence of its window.
			if leader(view) == i {
				for seq := n.D + 1; seq <= n.D+c.w && seq <= maxSeq; seq++ {
					if n.Slot[seq-1] {
						continue
					}
					// Its first value, or its second if the view restarted without the first.
					which := s.PP[view][seq-1]
					if which >= 3 {
						break
					}
					next := *s
					val := 1 + 2*view + int8(which&1)
					next.PP[view][seq-1] |= 1 << (which & 1)
					next.Nodes[i].Ent[seq-1] = entry{Val: val}
					next.Nodes[i].Slot[seq-1] = true
					next.Prep[i][seq-1] |= 1 << uint(val)
					add(next, "node %d proposes value %d for sequence %d in view %d", i, val, seq, view)
					break
				}
			}
			for seq := n.D + 1; seq <= n.D+c.w && seq <= maxSeq; seq++ {
				e := n.Ent[seq-1]
				// A follower accepts the pre-prepare of the sequence: one per sequence, in order.
				if !n.Slot[seq-1] && leader(view) != i && lowerAre(n, seq, false) {
					for _, val := range []int8{1 + 2*view, 2 + 2*view} {
						if !c.proposed(s, seq, val) {
							continue
						}
						next := *s
						next.Nodes[i].Ent[seq-1] = entry{Val: val}
						next.Nodes[i].Slot[seq-1] = true
						next.Prep[i][seq-1] |= 1 << uint(val)
						add(next, "node %d accepts the pre-prepare of value %d for sequence %d in view %d", i, val, seq, view)
					}
				}
				if !n.Slot[seq-1] {
					continue
				}
				// A prepare quorum: the node records the proposal as prepared and signs its commit.
				if !e.Prep && c.votes(&s.Prep, i, seq, e.Val) >= quorum-1 && (!c.r1 || lowerAre(n, seq, true)) {
					next := *s
					next.Nodes[i].Ent[seq-1].Prep = true
					next.Com[i][seq-1] |= 1 << uint(e.Val)
					add(next, "node %d has a prepare quorum for value %d at sequence %d and signs its commit", i, e.Val, seq)
				}
				// A commit quorum for the lowest sequence: the node delivers.
				if e.Prep && seq == n.D+1 && c.votes(&s.Com, i, seq, e.Val) >= quorum-1 {
					next := *s
					c.deliver(&next.Nodes[i], seq, e.Val)
					add(next, "node %d delivers value %d at sequence %d", i, e.Val, seq)
				}
			}
		}

		// A node catches up on a decision that holds a quorum of signatures (a sync); its view, if it runs one,
		// restarts with the same number.
		if seq := n.D + 1; seq <= maxSeq {
			for _, val := range c.certifiedValues(s, seq) {
				next := *s
				c.deliver(&next.Nodes[i], seq, val)
				if !c.changing(n) && !c.keeps() {
					restartView(&next.Nodes[i])
				}
				add(next, "node %d catches up on value %d at sequence %d", i, val, seq)
			}
		}
		// The view of a node restarts with the same number, without a catch-up.
		if c.restart && !c.changing(n) && !c.keeps() {
			next := *s
			restartView(&next.Nodes[i])
			if next != *s {
				add(next, "the view %d of node %d restarts", view, i)
			}
		}

		// A node leaves its view, or gives up the change it is in, and reports its proposals in flight.
		target := n.View + 1
		if c.changing(n) {
			target = n.Target + 1
		}
		if target <= c.views {
			next := *s
			m := &next.Nodes[i]
			m.Target = target
			m.Carrying, m.CBase, m.CLen, m.CPrefix = false, 0, 0, [maxSeq]int8{}
			vd := viewData{Sent: true, D: m.D}
			for seq := m.D + 1; seq <= maxSeq; seq++ {
				vd.Ent[seq-1] = m.Ent[seq-1]
			}
			next.VD[i][target] = vd
			add(next, "node %d sends its view data for view %d: delivered %d, in flight %v", i, target, vd.D, vd.Ent)
		}

		if !c.changing(n) {
			continue
		}
		// The correct leader of the next view sends its new view message, once.
		if leader(n.Target) == i && !s.NV[n.Target].Sent {
			for _, nv := range c.newViews(s, n.Target, i) {
				next := *s
				next.NV[n.Target] = nv
				add(next, "node %d sends the new view message of view %d: base %d, carried %v", i, n.Target, nv.Base, nv.Prefix)
			}
		}
		if !n.Carrying {
			// A node accepts a new view message once it delivered what the message starts from.
			var offered []newView
			if leader(n.Target) == c.byz && !(c.oneNV && s.NV[n.Target].Sent) {
				offered = c.newViews(s, n.Target, -1)
			} else if s.NV[n.Target].Sent {
				offered = []newView{s.NV[n.Target]}
			}
			for _, nv := range offered {
				if n.D < nv.Base {
					continue
				}
				next := *s
				m := &next.Nodes[i]
				m.Carrying, m.CBase, m.CLen, m.CPrefix = true, nv.Base, nv.Len, nv.Prefix
				if c.oneNV {
					next.NV[n.Target] = nv
				}
				add(next, "node %d accepts the new view message of view %d: base %d, carried %v", i, n.Target, nv.Base, nv.Prefix)
			}
			continue
		}
		seq := n.D + 1
		if seq > n.CBase+n.CLen {
			// Everything carried is delivered: the view starts, and what was in flight above its first
			// sequence is forgotten.
			next := *s
			m := &next.Nodes[i]
			m.View, m.Target = n.Target, 0
			m.Carrying, m.CBase, m.CLen, m.CPrefix = false, 0, 0, [maxSeq]int8{}
			restartView(m)
			add(next, "node %d starts view %d at sequence %d", i, n.Target, m.D+1)
			continue
		}
		val := n.CPrefix[seq-1]
		if s.Com[i][seq-1]&(1<<uint(val)) == 0 || (c.evidence && n.Ent[seq-1] != entry{val, true}) {
			next := *s
			next.Com[i][seq-1] |= 1 << uint(val)
			if c.evidence {
				next.Nodes[i].Ent[seq-1] = entry{val, true}
			}
			add(next, "node %d signs the commit of the carried value %d at sequence %d", i, val, seq)
		} else if c.votes(&s.Com, i, seq, val) >= quorum-1 {
			next := *s
			c.deliver(&next.Nodes[i], seq, val)
			add(next, "node %d delivers the carried value %d at sequence %d", i, val, seq)
		}
	}
	return steps
}

// violation describes what is wrong with the state, or returns "".
func (c config) violation(s *state) string {
	for seq := int8(1); seq <= maxSeq; seq++ {
		if vals := c.certifiedValues(s, seq); len(vals) > 1 {
			return fmt.Sprintf("sequence %d: the values %v each hold the commit signatures of a quorum", seq, vals)
		}
		delivered := int8(0)
		for i := 0; i < nodes; i++ {
			if i == c.byz || s.Nodes[i].D < seq {
				continue
			}
			if delivered != 0 && s.Nodes[i].Del[seq-1] != delivered {
				return fmt.Sprintf("sequence %d: correct nodes delivered the values %d and %d", seq, delivered, s.Nodes[i].Del[seq-1])
			}
			delivered = s.Nodes[i].Del[seq-1]
		}
	}
	return ""
}

func main() {
	w := flag.Int("w", 2, "pipeline depth (1 or 2)")
	views := flag.Int("views", 1, "highest view (1 or 2)")
	byz := flag.Int("byz", 3, "the Byzantine node (0..3); the leader of view v is node v")
	r1 := flag.Bool("r1", true, "sign a commit only once the lower sequences of the window are prepared")
	evidence := flag.Bool("evidence", true, "record a carried proposal as prepared when its commit is signed")
	keep := flag.Bool("keep", true, "a view that restarts with the same number keeps what is in flight (depth above one)")
	restart := flag.Bool("restart", false, "a view may restart with the same number at any time")
	oneNV := flag.Bool("one-new-view", false, "a Byzantine leader sends the same new view message to every node")
	limit := flag.Int("limit", 150_000_000, "give up after this many states")
	flag.Parse()
	if *w < 1 || *w > maxSeq || *views < 1 || *views > maxView || *byz < 0 || *byz >= nodes {
		fmt.Fprintln(os.Stderr, "out of bounds")
		os.Exit(2)
	}
	c := config{w: int8(*w), views: int8(*views), byz: *byz, r1: *r1, evidence: *evidence, keep: *keep, restart: *restart, oneNV: *oneNV}
	settings := fmt.Sprintf("w=%d views=%d byz=%d r1=%v evidence=%v keep=%v restart=%v one-new-view=%v", *w, *views, *byz, *r1, *evidence, *keep, *restart, *oneNV)

	// A state is remembered by a 128-bit hash of it, and by the step that led to it: its parent and which of the
	// parent's steps it was. A trace is found again by taking these steps from the first state.
	type origin struct {
		parent int32
		step   uint16
	}
	seen := map[fingerprint]struct{}{fingerprintOf(&state{}): {}}
	origins := []origin{{parent: -1}}
	queue := []state{{}}
	for at := 0; len(queue) > 0; at++ {
		current := queue[0]
		queue = queue[1:]
		for k, st := range c.successors(&current) {
			print := fingerprintOf(&st.next)
			if _, known := seen[print]; known {
				continue
			}
			seen[print] = struct{}{}
			origins = append(origins, origin{int32(at), uint16(k)})
			queue = append(queue, st.next)
			if problem := c.violation(&st.next); problem != "" {
				var path []origin
				for n := int32(len(origins) - 1); n > 0; n = origins[n].parent {
					path = append(path, origins[n])
				}
				fmt.Printf("VIOLATION after %d states (%s)\n%s\n", len(origins), settings, problem)
				var from state
				for n := len(path) - 1; n >= 0; n-- {
					taken := c.successors(&from)[path[n].step]
					fmt.Printf("%3d. %s\n", len(path)-n, taken.label)
					from = taken.next
				}
				os.Exit(1)
			}
			if len(origins) >= *limit {
				fmt.Printf("GAVE UP after %d states (%s)\n", len(origins), settings)
				os.Exit(3)
			}
		}
	}
	fmt.Printf("no violation in %d states (%s)\n", len(origins), settings)
}
