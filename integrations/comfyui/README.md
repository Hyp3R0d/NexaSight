# ComfyUI Integration

NexaSight uses ComfyUI as a visual production microservice.

## Workflow Templates

| Template | Model | Purpose |
|---|---|---|
| `sdxl_base.json` | SDXL 1.0 | General text-to-image |
| `sdxl_inpaint.json` | SDXL Inpaint | Local inpainting with mask |
| `flux_dev_t2i.json` | Flux.1-dev | High instruction-following T2I |
| `upscale_4x.json` | 4x-UltraSharp | Post-processing upscaling |

## Configuration

```env
COMFYUI_BASE_URL=http://127.0.0.1:8188
COMFYUI_DEFAULT_WORKFLOW=integrations/comfyui/sdxl_base.json
COMFYUI_TIMEOUT=600
COMFYUI_PERSIST_OUTPUTS=oss://nexasight-output/comfy/{date}/
```

## Usage

```python
from app.core.tools.comfyui_tool import ComfyUITool

tool = ComfyUITool(base_url=os.getenv("COMFYUI_BASE_URL"))
job = tool.submit(
    workflow_template="integrations/comfyui/sdxl_base.json",
    overrides={"positive_prompt": "cyberpunk skyline, ultra detail", "seed": 42},
)
result = tool.wait(job.prompt_id, timeout=600)
```
