"""Generate relocation-specific config and probe the exact stdio entry point."""
import asyncio,json,sys,os,uuid
from pathlib import Path
from studio import BASE,read
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client

def configuration():
    return dict(command=sys.executable,args=["-B","-X","utf8",str(BASE/"ps.py"),"mcp"],cwd=str(BASE))

def config():
    cfg=configuration()
    (BASE/"素材").mkdir(exist_ok=True)
    d=BASE/"本机配置"
    d.mkdir(exist_ok=True)
    data={"mcpServers":{"psstudio":cfg}}
    patch=[dict(id="mcp-psstudio",name="@deepseek-ai/dsh-mcp-client",config=dict(
        serverName="psstudio",transport="stdio",toolCallTimeoutMs=600000,**cfg))]
    for name,value in [("MCP.json",data),("harness.yml",[{"insert":patch}])]:
        text=json.dumps(value,ensure_ascii=False,indent=2)
        f=d/name
        if not f.exists() or f.read_text("utf8")!=text:f.write_text(text,encoding="utf8")
    print("当前路径配置",d)
    print(json.dumps(cfg,ensure_ascii=False,indent=2))

async def probe(real=False):
    async with stdio_client(StdioServerParameters(**configuration())) as (rx,tx):
        async with ClientSession(rx,tx) as client:
            await client.initialize()
            names=[t.name for t in (await client.list_tools()).tools]
            print("工具",names,flush=True)
            if len(names)!=8:raise RuntimeError("MCP 工具数异常")
            async def call(name,**args):
                result=await client.call_tool("studio_"+name,args)
                if result.isError:raise RuntimeError(result.content[0].text)
                print("PASS",name,flush=True)
                return result
            plan=read(BASE/"示例-图文名片.json")
            await call("guide")
            await call("check",plan=plan,files=[])
            invalid=await client.call_tool("studio_inspect_psd",{"file":"../outside.psd"})
            if not invalid.isError:raise RuntimeError("未拒绝无效路径")
            if real:
                await call("status")
                key="MCP体验-"+uuid.uuid4().hex[:8]
                await call("run",job=key,plan=plan,files=[])
                path=f"orders/{key}/{key}"
                await call("inspect_psd",file=path+".psd")
                preview=await call("preview",file=path+".png")
                if preview.content[0].type!="image":raise RuntimeError("预览异常")
                await call("export_layers",file=path+".psd",job=key+"-分层")
                drawing={"size":[360,300],"view":[360,300],"layers":{"base":"底","dot":"圆"},
                    "palette":{},"stages":[{"title":"画面","ops":[["base","B","FAF3DF"],["dot","O","113344",180,150,80,80]]}]}
                await call("draw",job=key+"-板绘",plan=drawing)
                print("成品",path)
    print("MCP 连接通过")
if __name__=="__main__":
    config()
    asyncio.run(probe("--full" in sys.argv))
