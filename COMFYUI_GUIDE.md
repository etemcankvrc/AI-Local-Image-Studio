# ComfyUI workflows

[Back to automatic generation and the full editor](README.md#comfyui-in-free)

## Import a workflow

![Illustrated example of a two-input workflow with a lake photograph and a sky reference.](media/comfy-import.gif)

1. Open **Full ComfyUI**. Choose **Workflow templates** for a local template, or use the **JSON / PNG** button for a trusted file. A PNG needs embedded ComfyUI workflow or prompt metadata.
2. Open **Inputs**. Match each file to its role. For a sky replacement workflow, put the landscape in the main image input and the sky in the reference input. Other workflows may expect a mask or a different order.
3. Send the workflow to the editor and confirm which files Studio may copy to the local input folder. Review any inputs that still point to the author's files.
4. Check the model loaders and required nodes. Select **Run** only after all required inputs are present. For workflows with **Save Image**, open **Outputs** to see the files.

**If the graph will not run**, check the missing items one at a time. A missing image needs a local file. A missing model needs a compatible weight file in the folder used by its loader. A missing node needs the corresponding extension. Review its source and license before installing it, then restart ComfyUI and reopen the workflow.

## Image to video

![Illustrated example of a 16-frame Lightning test with drifting clouds above a lake.](media/comfy-video.gif)

For this Free edition example, use Studio's installed **SD 1.5** model and a matching **AnimateDiff Lightning** motion module in ComfyUI format. The example uses four steps.

1. Open **ComfyUI → Video generation**. Select **Lightning** and the landscape video preset.
2. Choose your starting image. A landscape PNG, JPEG or WebP works for this example.
3. Set **4 steps** and **16 frames**. Try `Clouds drift slowly across the lake. The camera stays still.` Leave optional controls off for the first run.
4. Select **Generate video** once. Wait for completion, open the latest video and check the shoreline for movement. If it drifts, simplify the motion prompt before trying a longer clip.

**If Lightning is missing**, check that Studio detects SD 1.5 and that the motion file is in `ComfyUI-Bridge/models/animatediff_models/` under your Studio data folder. The four-step filename should end in `lightning_4step_comfyui.safetensors`. Refresh the model list after adding it. The eight-step module uses its own file.

Studio's guided video mode saves completed clips in the **ComfyUI** subfolder of your chosen output directory. Graphs run directly in the full editor use the destination set by their output nodes.
