
console.log("script.js loaded!");

const video = document.getElementById("video");
const messageBox = document.getElementById("messageBox");
const markBtn = document.getElementById("markBtn");

async function loadModels() {
  await faceapi.nets.tinyFaceDetector.loadFromUri('models');
  await faceapi.nets.faceRecognitionNet.loadFromUri('models');
  await faceapi.nets.faceLandmark68Net.loadFromUri('models');
  console.log("Models loaded");
}

async function startCamera() {
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ video: {} });
    video.srcObject = stream;
    console.log("Camera started");
  } catch (error) {
    console.error("Camera error:", error);
    messageBox.textContent = "Camera access denied.";
  }
}

async function captureFaceEncoding() {
  const detection = await faceapi
    .detectSingleFace(video, new faceapi.TinyFaceDetectorOptions())
    .withFaceLandmarks()
    .withFaceDescriptor();

  if (!detection) return null;
  return Array.from(detection.descriptor);
}

async function markAttendance() {
  messageBox.style.color = 'black';
  messageBox.textContent = "Detecting face...";

  const encoding = await captureFaceEncoding();

  if (!encoding) {
    messageBox.style.color = 'red';
    messageBox.textContent = "No face detected. Try again.";
    return;
  }

  try {
    const res = await fetch("http://127.0.0.1:5000/submit-attendance", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        face_encoding: encoding,
        method: "face"
      }),
    });

    const data = await res.json();

    if (res.ok) {
      messageBox.style.color = 'green';
      messageBox.textContent = data.message;
    } else {
      messageBox.style.color = 'red';
      messageBox.textContent = data.error || "Error marking attendance.";
    }
  } catch (error) {
    messageBox.style.color = 'red';
    messageBox.textContent = "Server error. Check backend.";
    console.error(error);
  }
}

// Only ONE window.onload is allowed
window.onload = async () => {
  await loadModels();
  await startCamera();
  markBtn.addEventListener("click", markAttendance);
};
