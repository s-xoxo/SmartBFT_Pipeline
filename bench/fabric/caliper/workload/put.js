'use strict';

const fs = require('fs');
const path = require('path');
const { WorkloadModuleBase } = require('@hyperledger/caliper-core');

// Every transaction writes a new key without reading it.
class Put extends WorkloadModuleBase {
    constructor() {
        super();
        this.next = 0;
        this.value = 'v'.repeat(64);
        this.latencies = [];
    }

    async submitTransaction() {
        this.next++;
        const sent = Date.now();
        const result = await this.sutAdapter.sendRequests({
            contractId: 'kv',
            contractFunction: 'put',
            contractArguments: [`k_${this.workerIndex}_${this.roundIndex}_${this.next}`, this.value],
            readOnly: false,
        });
        // The latency of a committed transaction in ms, by the times Caliper takes its own figures from.
        const status = Array.isArray(result) ? result[0] : result;
        if (status && status.GetStatus() === 'success') {
            const created = status.GetTimeCreate(), final = status.GetTimeFinal();
            this.latencies.push(created && final ? final - created : Date.now() - sent);
        }
    }

    // Caliper reports the average, the minimum and the maximum only: with LAT_DIR set every latency is kept.
    async cleanupWorkloadModule() {
        if (process.env.LAT_DIR) {
            fs.writeFileSync(path.join(process.env.LAT_DIR, `worker-${this.workerIndex}.json`), JSON.stringify(this.latencies));
        }
    }
}

module.exports.createWorkloadModule = () => new Put();
