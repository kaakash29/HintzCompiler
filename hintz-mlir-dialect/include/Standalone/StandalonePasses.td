// BEGINNER NOTE: This TableGen file is a blueprint. MLIR generates C++ code from it during build.
//===- StandalonePsss.td - Standalone dialect passes -------*- tablegen -*-===//
//
// This file is licensed under the Apache License v2.0 with LLVM Exceptions.
// See https://llvm.org/LICENSE.txt for license information.
// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
//
//===----------------------------------------------------------------------===//

#ifndef STANDALONE_PASS
#define STANDALONE_PASS

include "mlir/Pass/PassBase.td"

def StandaloneSwitchBarFoo: Pass<"hintz-switch-bar-foo", "::mlir::ModuleOp"> {
  let summary = "Switches the name of a FuncOp named `bar` to `foo` and folds.";
  let description = [{
    Switches the name of a FuncOp named `bar` to `foo` and folds.
    ```
    func.func @bar() {
      return
    }
    // Gets transformed to:
    func.func @foo() {
      return
    }
    ```
  }];
}

def StandaloneConvertHintzToArithFunc
    : Pass<"convert-hintz-to-arith-func", "::mlir::ModuleOp"> {
  let summary = "Lower hintz scalar ops to arith/func/memref.";
  let description = [{
    Converts the current Hintz scalar ops to core MLIR dialects:
    - hintz.const -> arith.constant
    - hintz.add -> arith.addi
    - hintz.sub -> arith.subi
    - hintz.mul -> arith.muli
    - hintz.div -> arith.divsi
    - hintz.alloca -> memref.alloca
    - hintz.store -> memref.store
    - hintz.load -> memref.load
    - hintz.return -> func.return
  }];
}

#endif // STANDALONE_PASS
