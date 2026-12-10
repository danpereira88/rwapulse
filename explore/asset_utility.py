"""Read-only Aave Horizon research. No wallets, credentials or transaction signing.

Independent of production ingestion and dashboard. Explicit block and coverage;
reserve-level claims are not corporate demand, or attribution of debt to collateral.
"""
import argparse
import csv
import json
import os
import time
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

POOL = "0xAe05Cd22df81871bc7cC2a04BeCfb516bFe332C8"
SOURCE = "https://aave.com/docs/aave-v3/horizon"
ZERO = "0x" + "0"*40
RPCS = ["https://ethereum-rpc.publicnode.com", "https://eth.llamarpc.com", "https://rpc.ankr.com/eth"]

def ratio(n, d):
    return float(n/d) if d > 0 else None

def words(raw):
    if len(raw)%32: raise ValueError("non-word ABI output")
    return [int.from_bytes(raw[i:i+32],"big") for i in range(0,len(raw),32)]

def addr(w):
    if w >= 2**160: raise ValueError("invalid address word")
    return "0x"+format(w,"040x")

def decode_addresses(raw):
    w=words(raw)
    if len(w)<2 or w[0]!=32 or w[1]!=len(w)-2:
        raise ValueError("invalid address array")
    return [addr(x) for x in w[2:]]

def utc(ts):
    return datetime.fromtimestamp(ts,timezone.utc)

def timing(ts):
    d=utc(ts)
    # UTC weekend is reproducible, not a bank cutoff or evidence of urgency.
    return "weekend_utc" if d.weekday()>=5 else "weekday_utc"

def decimal_amount(raw, decimals):
    if not 0<=decimals<=36: raise ValueError("invalid decimals")
    return Decimal(raw)/(Decimal(10)**decimals)

def rpc_client():
    from web3 import Web3
    for url in [os.environ.get("RPC_ETHEREUM","")]+RPCS:
        if not url: continue
        try:
            w=Web3(Web3.HTTPProvider(url,request_kwargs={"timeout":12}))
            if w.eth.chain_id==1:
                return w
        except Exception:
            pass
    raise RuntimeError("Ethereum RPC unavailable")

def call(w, to, sig, block, arg=None):
    data=w.keccak(text=sig)[:4]
    if arg is not None:
        data+=bytes.fromhex(arg[2:]).rjust(32,b"\x00")
    for attempt in range(3):
        try:
            return bytes(w.eth.call({"to":w.to_checksum_address(to),"data":data},block_identifier=block))
        except Exception:
            if attempt==2: raise
            time.sleep(attempt+1)

def scalar(w,to,sig,block,arg=None):
    a=words(call(w,to,sig,block,arg))
    if len(a)!=1: raise ValueError("expected scalar")
    return a[0]

def symbol(w,token,block):
    from eth_abi import decode
    raw=call(w,token,"symbol()",block)
    if len(raw)==32:
        return raw.rstrip(b"\x00").decode("utf-8",errors="replace")
    return decode(["string"],raw)[0]

def snapshot(w, block):
    pool=POOL
    provider=addr(scalar(w,pool,"ADDRESSES_PROVIDER()",block))
    data=addr(scalar(w,provider,"getPoolDataProvider()",block))
    oracle=addr(scalar(w,provider,"getPriceOracle()",block))
    base=addr(scalar(w,oracle,"BASE_CURRENCY()",block))
    unit=scalar(w,oracle,"BASE_CURRENCY_UNIT()",block)
    # USD Aave oracle uses zero address and 1e8 unit. Unknown denomination fails closed.
    if base!=ZERO or unit!=10**8: raise ValueError("unexpected oracle currency")
    reserves=decode_addresses(call(w,pool,"getReservesList()",block))
    rows=[];errors=[]
    for asset in reserves:
        try:
            s=symbol(w,asset,block)
            decimals=scalar(w,asset,"decimals()",block)
            config=words(call(w,data,"getReserveConfigurationData(address)",block,asset))
            # Aave V3 PoolDataProvider: decimals, LTV, liquidationThreshold,
            # liquidationBonus, reserveFactor, usageAsCollateral, borrowing,
            # stableBorrowing, active, frozen. Require exact shape.
            if len(config)!=10 or config[0]!=decimals or any(v not in (0,1) for v in config[5:]):
                raise ValueError("unexpected configuration ABI")
            tokens=words(call(w,data,"getReserveTokensAddresses(address)",block,asset))
            if len(tokens)!=3: raise ValueError("unexpected reserve tokens ABI")
            at,stable,var=map(addr,tokens)
            price=Decimal(scalar(w,oracle,"getAssetPrice(address)",block,asset))/unit
            if price<=0: raise ValueError("nonpositive oracle price")
            supplied=decimal_amount(scalar(w,at,"totalSupply()",block),decimals)
            debt=sum((decimal_amount(scalar(w,t,"totalSupply()",block),decimals) for t in (stable,var) if t!=ZERO),Decimal(0))
            cash=decimal_amount(scalar(w,asset,"balanceOf(address)",block,at),decimals)
            rows.append(dict(asset=asset,symbol=s,block=block,price_usd=float(price),
                supplied_usd=float(supplied*price),debt_usd=float(debt*price),
                reserve_cash_usd=float(cash*price),debt_share_of_supply=ratio(debt,supplied),
                debt_share_of_debt_plus_cash=ratio(debt,debt+cash),
                collateral_enabled=bool(config[5]),borrowing_enabled=bool(config[6]),
                active=bool(config[8]),frozen=bool(config[9]),ltv_bps=config[1],
                liquidation_threshold_bps=config[2],a_token=at,decimals=decimals))
        except Exception as e:
            errors.append({"asset":asset,"error":type(e).__name__})
    return rows,errors,len(reserves)

def summarize(rows, errors, expected):
    # Collateral-enabled reserves are supplied balances, not proof all are pledged.
    # Horizon's documented market separates RWA collateral and stablecoin funding.
    collateral=sum(r["supplied_usd"] for r in rows if r["collateral_enabled"])
    debt=sum(r["debt_usd"] for r in rows)
    return {"reserves_read":len(rows),"reserves_expected":expected,
            "coverage_complete":len(rows)==expected and not errors,
            "observed_collateral_enabled_supply_usd":collateral,
            "observed_debt_usd":debt,
            "note":"Partial sums if coverage incomplete. No asset-specific debt allocation, corporate identity, or committed credit inferred."}

# Pool event topics and amount field index in nonindexed ABI data.
# Aave V3 Supply(reserve indexed,user,onBehalfOf indexed,amount,referralCode indexed)
# Borrow(reserve indexed,user,onBehalfOf indexed,amount,interestRateMode,borrowRate,referralCode indexed)
# Repay(reserve indexed,user indexed,repayer indexed,amount,useATokens)
# Withdraw(reserve indexed,user indexed,to indexed,amount)
EVENTS={
    "Supply":("Supply(address,address,address,uint256,uint16)",1),
    "Borrow":("Borrow(address,address,address,uint256,uint8,uint256,uint16)",1),
    "Repay":("Repay(address,address,address,uint256,bool)",0),
    "Withdraw":("Withdraw(address,address,address,uint256)",0),
}

def event_key(chain, log):
    return (chain,log["transactionHash"].hex(),int(log["logIndex"]))

def collect_events(w, first, last, rows):
    topics={w.keccak(text=sig).hex().removeprefix("0x"):(name,i) for name,(sig,i) in EVENTS.items()}
    lookup={r["asset"].lower():r for r in rows}
    result=[];failed=[];seen=set();times={}
    def chunk(lo,hi):
        try:
            logs=w.eth.get_logs({"address":w.to_checksum_address(POOL),"fromBlock":lo,"toBlock":hi,
                                "topics":[["0x"+t for t in topics]]})
            # Split suspicious large responses instead of treating capped logs as complete.
            if len(logs)>=1000:
                raise ValueError("possible provider limit")
        except Exception:
            if hi-lo>=100:
                mid=(lo+hi)//2;chunk(lo,mid);chunk(mid+1,hi)
            else:
                failed.append([lo,hi])
            return
        for log in logs:
            try:
                k=event_key(1,log)
                if k in seen: continue
                name,i=topics[log["topics"][0].hex().removeprefix("0x")]
                asset="0x"+log["topics"][1].hex().removeprefix("0x")[-40:]
                bn=int(log["blockNumber"])
                if bn not in times: times[bn]=int(w.eth.get_block(bn)["timestamp"])
                raw=words(bytes(log["data"]))[i]
                r=lookup.get(asset)
                amount=str(decimal_amount(raw,r["decimals"])) if r else None
                result.append({"event":name,"asset":asset,"symbol":r["symbol"] if r else None,
                               "tx_hash":k[1],"log_index":k[2],"block":bn,
                               "timestamp_utc":utc(times[bn]).isoformat(),"timing":timing(times[bn]),
                               "amount_raw":str(raw),"amount_token":amount})
                seen.add(k)
            except Exception as e:
                failed.append({"block":int(log["blockNumber"]),"error":type(e).__name__})
    for lo in range(first,last+1,2000): chunk(lo,min(lo+1999,last))
    return result,failed

def write_csv(path,rows):
    if not rows:
        path.write_text("")
        return
    with path.open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader();writer.writerows(rows)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--output",default="utility-output")
    p.add_argument("--event-blocks",type=int,default=0,help="Bounded optional event window, not a fixed number of days")
    a=p.parse_args()
    if not 0<=a.event_blocks<=60000: p.error("event-blocks must be 0..60000")
    out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
    w=rpc_client();block=w.eth.block_number-64
    header=w.eth.get_block(block)
    rows,errors,n=snapshot(w,block)
    meta={"source":SOURCE,"chain_id":1,"pool":POOL,"block":block,
          "block_hash":header["hash"].hex(),"as_of":utc(header["timestamp"]).isoformat(),
          **summarize(rows,errors,n),"reserve_errors":errors}
    write_csv(out/"horizon_reserves.csv",rows)
    if a.event_blocks:
        first=block-a.event_blocks+1
        events,failed=collect_events(w,first,block,rows)
        meta["event_window"]={"first":first,"last":block,
            "first_utc":utc(w.eth.get_block(first)["timestamp"]).isoformat(),
            "last_utc":meta["as_of"],"failed_ranges_or_events":failed,"complete":not failed,
            "observed_count":len(events)}
        write_csv(out/"horizon_events.csv",events)
    (out/"horizon_metadata.json").write_text(json.dumps(meta,indent=2)+"\n")
    print(json.dumps(meta))
    for r in rows:
        print("RESERVE",r["symbol"],round(r["supplied_usd"],2),round(r["debt_usd"],2),round(r["reserve_cash_usd"],2))
    if not meta["coverage_complete"] or not rows or (a.event_blocks and not meta["event_window"]["complete"]):
        raise SystemExit(2)

if __name__=="__main__":
    main()
