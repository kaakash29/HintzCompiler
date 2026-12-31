// BEGINNER NOTE: This MLIR test file is input for automated checks of dialect behavior and tooling.
// RUN: hintz-opt %s | hintz-opt | FileCheck %s

module {
    // CHECK-LABEL: func.func @const_add_return() -> i64
    func.func @const_add_return() -> i64 {
        // CHECK: %[[C0:.*]] = hintz.const 40 : i64
        %c0 = hintz.const 40 : i64
        // CHECK: %[[C1:.*]] = hintz.const 2 : i64
        %c1 = hintz.const 2 : i64
        // CHECK: %[[SUM:.*]] = hintz.add %[[C0]], %[[C1]] : i64
        %sum = hintz.add %c0, %c1 : i64
        // CHECK: hintz.return %[[SUM]] : i64
        hintz.return %sum : i64
    }

    // CHECK-LABEL: func.func @integer_arithmetic() -> i64
    func.func @integer_arithmetic() -> i64 {
        // CHECK: %[[TWENTY:.*]] = hintz.const 20 : i64
        %twenty = hintz.const 20 : i64
        // CHECK: %[[TWO:.*]] = hintz.const 2 : i64
        %two = hintz.const 2 : i64
        // CHECK: %[[DIFF:.*]] = hintz.sub %[[TWENTY]], %[[TWO]] : i64
        %diff = hintz.sub %twenty, %two : i64
        // CHECK: %[[PRODUCT:.*]] = hintz.mul %[[DIFF]], %[[TWO]] : i64
        %product = hintz.mul %diff, %two : i64
        // CHECK: %[[QUOTIENT:.*]] = hintz.div %[[PRODUCT]], %[[TWO]] : i64
        %quotient = hintz.div %product, %two : i64
        // CHECK: hintz.return %[[QUOTIENT]] : i64
        hintz.return %quotient : i64
    }

    // CHECK-LABEL: func.func @scalar_slot_roundtrip() -> i64
    func.func @scalar_slot_roundtrip() -> i64 {
        // CHECK: %[[SLOT:.*]] = hintz.alloca : memref<i64>
        %slot = hintz.alloca : memref<i64>
        // CHECK: %[[VALUE:.*]] = hintz.const 9 : i64
        %value = hintz.const 9 : i64
        // CHECK: hintz.store %[[VALUE]], %[[SLOT]] : i64, memref<i64>
        hintz.store %value, %slot : i64, memref<i64>
        // CHECK: %[[LOAD:.*]] = hintz.load %[[SLOT]] : memref<i64> -> i64
        %load = hintz.load %slot : memref<i64> -> i64
        // CHECK: hintz.return %[[LOAD]] : i64
        hintz.return %load : i64
    }

    // CHECK-LABEL: func.func @signed_remainder(
    func.func @signed_remainder(%a: i64, %b: i64) -> i64 {
        // CHECK: hintz.rem {{.*}} : i64
        %remainder = hintz.rem %a, %b : i64
        hintz.return %remainder : i64
    }
}
