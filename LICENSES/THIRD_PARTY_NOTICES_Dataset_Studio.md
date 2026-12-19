# AI Local Dataset Studio — Third-party notices

AI Local Dataset Studio runs next to AI Local Image Studio and uses its data folder, its Python environment and
its license texts (see `THIRD_PARTY_NOTICES.md` in this folder for the software installed there).
No model is bundled in the download. Every model below is fetched **only after you approve it**, from its official
source, into the data folder you chose (`models/dataset`, `models/detect`, `models/caption`). A copy of the license
text is placed next to each downloaded file (`LICENSE_<name>.txt`).

| Component | Used for | License | Source | License text |
|---|---|---|---|---|
| MediaPipe person detector (Google, `person_detection_mediapipe_2023mar.onnx`) | finding people (anatomy, place) | Apache-2.0 | github.com/opencv/opencv_zoo | `Apache-2.0.txt` |
| MediaPipe pose landmarks (Google, `pose_estimation_mediapipe_2023mar.onnx`) | body skeleton, joint angles (anatomy) | Apache-2.0 | github.com/opencv/opencv_zoo | `Apache-2.0.txt` |
| SFace face recognition (`face_recognition_sface_2021dec.onnx`) | leaving out other people (face goal only; nothing is stored) | Apache-2.0 | github.com/opencv/opencv_zoo | `Apache-2.0.txt` |
| YuNet face detector (`face_detection_yunet_2023mar.onnx`, shared with Image Studio) | finding faces | MIT | github.com/opencv/opencv_zoo | `MIT_YuNet.txt` |
| Florence-2 base (Microsoft; florence-community/Florence-2-base-ft, shared with Image Studio) | optional descriptions | MIT | huggingface.co/florence-community/Florence-2-base-ft | `MIT_Florence-2.txt` |
| NudeNet 640m detector (notAI-tech, `640m.onnx`; `320n.onnx` as fallback) | NSFW check of every exported picture (exposed breasts / genitals / anus / buttocks) | AGPL-3.0 | github.com/notAI-tech/NudeNet (release v3.4-weights) | `AGPL-3.0_NudeNet.txt` |
| Falconsai NSFW image detection (ViT) | NSFW check (whole-picture score) | Apache-2.0 | huggingface.co/Falconsai/nsfw_image_detection | `Apache-2.0.txt` |
| OpenCV (opencv-python-headless, shared with Image Studio) | image / video reading, running the models | Apache-2.0 (bundled FFmpeg: LGPL-2.1, dynamically linked) | pypi.org/project/opencv-python-headless | `Apache-2.0.txt` |

The pre- and post-processing of the MediaPipe person detector and pose landmark models is adapted from the
Apache-2.0 licensed demos in OpenCV Zoo (`models/person_detection_mediapipe/mp_persondet.py`,
`models/pose_estimation_mediapipe/mp_pose.py`, commit 48b10fa505aeb51fbd127fc60a5c660040e823b7).

NudeNet's weights are AGPL-3.0. They are not part of this download: the program fetches them from the official NudeNet release only after you approve it and runs them with its own OpenCV code (no NudeNet code is included). The NSFW check only writes what it finds (captions, `dataset.json`, `_nsfw_report.txt`); it never uploads or shares pictures.

## Your responsibility

- Use only pictures and videos you have the right to use. If people can be recognised in them, make sure they
  agree to being used for AI training.
- The use restrictions of the models you train with these datasets (for example CreativeML OpenRAIL-M /
  OpenRAIL++-M for Stable Diffusion 1.5 / SDXL) also apply to the datasets made here.
- Face recognition runs only on this computer, only for the "Face / character" goal and only to separate other
  people; the face fingerprints live in memory during the analysis and are never written to disk.
- Curator (1.3.0): Qwen3-VL-4B (Apache-2.0, Alibaba Qwen team) runs through Ollama (MIT) on this computer and is
  downloaded only after your approval. Small photos are upscaled with Real-ESRGAN (BSD-3-Clause) and, where the
  target model supports it, with that image model under its own license.
