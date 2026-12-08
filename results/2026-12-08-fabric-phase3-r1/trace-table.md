| |r1t-base-n8-w4|r1t-opt-n8-w4|r1t-base-n16-w4|r1t-opt-n16-w4|
|---|---:|---:|---:|---:|
|blocks/s|33.85|34.05|16.97|17.45|
|tx/s|338.3|340.4|166.0|167.7|
|tx/block|9.99|10.0|9.79|9.61|
|in flight on the leader (mean)|4.01|3.99|3.28|3.18|
|leader: batch wait p50|0.008|0.009|0.008|0.009|
|leader: propose to delivered p50|102.358|98.954|169.64|167.236|
|leader: propose to delivered p95|207.241|224.081|349.086|315.787|
|  proposal verified and persisted|5.329|4.228|13.169|11.712|
|  until the quorum of prepares arrived|59.556|57.181|81.829|76.777|
|  until it was counted|0.007|0.007|0.013|0.02|
|  signed and persisted|2.421|2.547|5.686|6.401|
|  until the quorum of commits arrived|26.666|26.628|31.168|30.925|
|  until it was verified and counted|0.834|0.776|6.399|6.736|
|  wait for earlier sequences|0.014|0.015|0.024|0.025|
|  delivery|0.737|0.809|1.223|1.463|
|follower: pre-prepare to delivered p50|66.766|64.809|109.082|105.864|
|transit pre-prepare p50|26.232|26.227|28.155|27.961|
|transit pre-prepare p95|31.722|32.212|49.502|51.464|
|transit prepare p50|26.056|26.024|27.468|27.409|
|transit prepare p95|31.031|31.535|46.534|45.824|
|transit commit p50|26.131|26.15|27.754|27.844|
|transit commit p95|30.903|33.001|46.292|48.81|
|rx wait p50|0.041|0.043|3.912|3.004|
|rx wait p95|24.544|23.833|66.17|57.793|
|rx wait p99|64.658|65.89|133.131|106.782|
|hol p50 (all nodes)|0.014|0.015|0.025|0.025|
|hol p95 (all nodes)|0.127|0.154|0.768|1.012|
|hol mean (all nodes)|0.12|0.233|0.392|0.457|
|fsync p50|2.187|2.249|4.357|4.765|
|fsync p95|15.104|15.594|28.365|26.404|
|fsync p99|33.512|39.388|51.563|50.576|
|send queue wait p50|0.09|0.09|0.28|0.251|
|send queue wait p99|2.636|2.703|8.903|8.064|
|send queue longest|10|9|9|9|
|send call p50|0.004|0.004|0.003|0.004|
|send call p99|0.108|0.123|1.194|1.259|
|view goroutine busy, leader|0.4891|0.4801|0.5795|0.5479|
|view goroutine busy, followers (median)|0.5232|0.4965|0.5947|0.5284|
|goroutine wake-up late p50|0.605|0.627|0.994|0.974|
|goroutine wake-up late p99|14.574|18.0|31.272|32.688|
|submit p50|0.024|0.023|0.026|0.024|
|submit p99|4.332|5.307|14.343|13.432|
|submits/s per orderer|336.9|335.6|161.6|161.8|
|messages sent per sequence (cluster)|127.7|127.4|538.1|538.1|
|bytes sent per sequence (cluster)|256027|256154|599872|586064|
|CPU cores used, orderers|2.88|2.6|3.79|3.61|
|CPU cores used, peer|0.929|0.958|1.205|1.234|
|CPU ms per block, all orderers|106.32|95.34|278.02|255.72|
|commit signatures verified per sequence per node|5.0|5.0|10.0|10.0|
|wire encodings per sequence (cluster)|24.81|24.42|74.45|73.89|
|wire encodings per message sent|0.194|0.1917|0.1363|0.1368|
|allocated kB per block (all orderers)|36753.0|36412.1|80859.1|77686.3|
|allocated objects per block|74096|66634|177893|158407|
|GC CPU ms per block|28.453|30.434|209.321|206.841|
|GC cores (all orderers)|0.963|1.0363|3.5512|3.6093|
|goroutines per orderer (median)|137|137|234|233|
|goroutines per orderer (max)|193|241|393|394|
|runnable goroutine wait p50 (us)|2.0|3.1|2.6|3.6|
|runnable goroutine wait p99 (us)|4194.3|5242.9|8388.6|7340.0|
|times a goroutine became runnable, per block|305|288|1342|1170|
|time stalled for CPU, orderers (median %)|7.43|7.06|12.24|11.52|
|time stalled for IO, orderers (median %)|0.9|0.93|0.83|0.87|
|time stalled for CPU, peer (%)|13.9|13.67|24.41|24.23|
|VM: processors busy (of vm.cpus)|4.34|4.06|5.63|5.49|
|VM: of which kernel network work (softirq)|0.37|0.39|0.38|0.4|
|VM: some task waited for a processor (%)|33.8|32.2|50.6|49.3|
