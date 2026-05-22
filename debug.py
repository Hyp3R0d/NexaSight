import traceback
from tests.test_video_audio_flow import test_audio_flow_with_mock, test_video_flow_with_mock

def run_debug():
    with open("err.txt", "w") as f:
        try:
            test_audio_flow_with_mock()
            f.write("AUDIO PASSED\n")
        except Exception as e:
            f.write(f"AUDIO FAILED: {str(e)}\n")
            f.write(traceback.format_exc() + "\n")

        try:
            test_video_flow_with_mock()
            f.write("VIDEO PASSED\n")
        except Exception as e:
            f.write(f"VIDEO FAILED: {str(e)}\n")
            f.write(traceback.format_exc() + "\n")

if __name__ == "__main__":
    run_debug()
