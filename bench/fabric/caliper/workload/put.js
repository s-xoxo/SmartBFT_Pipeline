'use strict';

const { WorkloadModuleBase } = require('@hyperledger/caliper-core');

// Every transaction writes a new key without reading it.
class Put extends WorkloadModuleBase {
    constructor() {
        super();
        this.next = 0;
        this.value = 'v'.repeat(64);
    }

    async submitTransaction() {
        this.next++;
        await this.sutAdapter.sendRequests({
            contractId: 'kv',
            contractFunction: 'put',
            contractArguments: [`k_${this.workerIndex}_${this.roundIndex}_${this.next}`, this.value],
            readOnly: false,
        });
    }
}

module.exports.createWorkloadModule = () => new Put();
