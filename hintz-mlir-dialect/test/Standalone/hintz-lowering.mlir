// BEGINNER NOTE: This MLIR test file is input for automated checks of dialect behavior and tooling.
// RUN: hintz-opt %s --convert-hintz-to-arith-func | FileCheck %s --implicit-check-not=hintz.

module {
  func.func @remainder(%a: i64, %b: i64) -> i64 {
    %r = hintz.rem %a, %b : i64
    hintz.return %r : i64
  }
  func.func @compare(%a: i64, %b: i64) -> i64 {
    %eq = hintz.eq %a, %b : i64
    %ne = hintz.ne %a, %b : i64
    %lt = hintz.lt %a, %b : i64
    %le = hintz.le %a, %b : i64
    %gt = hintz.gt %a, %b : i64
    %ge = hintz.ge %a, %b : i64
    %s1 = hintz.add %eq, %ne : i64
    %s2 = hintz.add %lt, %le : i64
    %s3 = hintz.add %gt, %ge : i64
    %s4 = hintz.add %s1, %s2 : i64
    %s5 = hintz.add %s4, %s3 : i64
    hintz.return %s5 : i64
  }
  func.func @main(%a: i64, %b: i64, %c: i64, %d: i64) -> i64 {
    %0 = hintz.alloca : memref<i64>
    %1 = hintz.const 1 : i64
    hintz.store %1, %0 : i64, memref<i64>
    %2 = hintz.load %0 : memref<i64> -> i64
    %4 = hintz.add %2, %a : i64
    %5 = hintz.sub %4, %b : i64
    %6 = hintz.mul %5, %c : i64
    %7 = hintz.div %6, %d : i64
    hintz.return %7 : i64
  }
}

// CHECK-LABEL: func.func @remainder(
// CHECK: arith.remsi
// CHECK-LABEL: func.func @compare(
// CHECK: arith.cmpi eq,
// CHECK: arith.extui
// CHECK: arith.cmpi ne,
// CHECK: arith.extui
// CHECK: arith.cmpi slt,
// CHECK: arith.extui
// CHECK: arith.cmpi sle,
// CHECK: arith.extui
// CHECK: arith.cmpi sgt,
// CHECK: arith.extui
// CHECK: arith.cmpi sge,
// CHECK: arith.extui
// CHECK-LABEL: func.func @main(
// CHECK-SAME: %[[A:.*]]: i64, %[[B:.*]]: i64, %[[C:.*]]: i64, %[[D:.*]]: i64) -> i64 {
// Constants may be hoisted by the greedy rewriter; their order is immaterial.
// CHECK-DAG: %[[SLOT:.*]] = memref.alloca() : memref<i64>
// CHECK-DAG: %[[ONE:.*]] = arith.constant 1 : i64
// CHECK: memref.store %[[ONE]], %[[SLOT]][] : memref<i64>
// CHECK: %[[LOAD:.*]] = memref.load %[[SLOT]][] : memref<i64>
// CHECK: %[[SUM:.*]] = arith.addi %[[LOAD]], %[[A]] : i64
// CHECK: %[[DIFF:.*]] = arith.subi %[[SUM]], %[[B]] : i64
// CHECK: %[[PRODUCT:.*]] = arith.muli %[[DIFF]], %[[C]] : i64
// CHECK: %[[QUOTIENT:.*]] = arith.divsi %[[PRODUCT]], %[[D]] : i64
// CHECK: return %[[QUOTIENT]] : i64
// CHECK-NOT: hintz.
