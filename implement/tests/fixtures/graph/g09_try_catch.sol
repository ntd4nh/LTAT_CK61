// SPDX-License-Identifier: MIT
pragma solidity ^0.8.4;

interface IOracle {
    function price() external returns (uint256);
}

// P-03 g09: try/catch với hai nhánh catch
contract G09 {
    uint256 public lastPrice;
    uint256 public failures;

    function update(IOracle oracle) public {
        try oracle.price() returns (uint256 p) {
            lastPrice = p;
        } catch Error(string memory) {
            failures += 1;
        } catch {
            failures += 2;
        }
        lastPrice = lastPrice + 1;
    }
}
