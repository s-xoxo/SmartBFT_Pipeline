// tcpprobe measures how late fixed-size messages arrive over one TCP connection.
//
//	tcpprobe recv :9000
//	tcpprobe send host:9000 <bytes> <interval ms> <count> [burst]
package main

import (
	"encoding/binary"
	"fmt"
	"io"
	"net"
	"os"
	"sort"
	"strconv"
	"time"
)

func main() {
	if os.Args[1] == "recv" {
		ln, err := net.Listen("tcp", os.Args[2])
		if err != nil {
			panic(err)
		}
		for {
			c, err := ln.Accept()
			if err != nil {
				panic(err)
			}
			go recv(c)
		}
	}
	size, _ := strconv.Atoi(os.Args[3])
	interval, _ := strconv.Atoi(os.Args[4])
	count, _ := strconv.Atoi(os.Args[5])
	burst := 1
	if len(os.Args) > 6 {
		burst, _ = strconv.Atoi(os.Args[6])
	}
	c, err := net.Dial("tcp", os.Args[2])
	if err != nil {
		panic(err)
	}
	buf := make([]byte, size)
	binary.BigEndian.PutUint32(buf[0:], uint32(size))
	tick := time.NewTicker(time.Duration(interval) * time.Millisecond)
	for i := 0; i < count; i++ {
		<-tick.C
		for b := 0; b < burst; b++ {
			binary.BigEndian.PutUint64(buf[4:], uint64(time.Now().UnixNano()))
			if _, err := c.Write(buf); err != nil {
				panic(err)
			}
		}
	}
	c.Close()
}

func recv(c net.Conn) {
	var lat []float64
	head := make([]byte, 12)
	for {
		if _, err := io.ReadFull(c, head); err != nil {
			break
		}
		size := binary.BigEndian.Uint32(head)
		sent := int64(binary.BigEndian.Uint64(head[4:]))
		if _, err := io.CopyN(io.Discard, c, int64(size)-12); err != nil {
			break
		}
		lat = append(lat, float64(time.Now().UnixNano()-sent)/1e6)
	}
	if len(lat) == 0 {
		return
	}
	tail := append([]float64(nil), lat[len(lat)/2:]...)
	sort.Float64s(tail)
	fmt.Printf("messages %d, second half latency ms: min %.0f median %.0f p90 %.0f max %.0f\n",
		len(lat), tail[0], tail[len(tail)/2], tail[len(tail)*9/10], tail[len(tail)-1])
}
