import cv2
import mediapipe as mp
import threading
import time
import numpy as np
from collections import deque
import math

class GestureController:
    def __init__(self):
        # Initialize MediaPipe
        self.mp_hands = mp.solutions.hands
        self.mp_face_mesh = mp.solutions.face_mesh
        self.mp_drawing = mp.solutions.drawing_utils
        
        # Enhanced hand detection setup with optimized parameters
        self.hands = self.mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=2,  # Support both hands
            min_detection_confidence=0.7,  # Higher for better accuracy
            min_tracking_confidence=0.5    # Balanced for stability
        )
        
        # Face mesh setup - optimized for performance
        self.face_mesh = self.mp_face_mesh.FaceMesh(
            static_image_mode=False,
            max_num_faces=1,
            refine_landmarks=False,
            min_detection_confidence=0.6,
            min_tracking_confidence=0.4
        )
        
        # Camera setup
        self.cap = None
        self.running = False
        self.thread = None
        
        # Enhanced gesture states
        self.face_tilt_direction = 0
        self.current_hand_gesture = "none"
        self.gesture_confidence = 0.0
        self.jump_command = "none"
        self.active_hand = "none"  # "left", "right", or "none"
        
        # Advanced gesture tracking with confidence scoring
        self.gesture_history = deque(maxlen=5)  # Short history for stability
        self.gesture_confidence_threshold = 0.7
        
        # Enhanced double jump detection
        self.gesture_sequence = deque(maxlen=10)
        self.last_confirmed_gesture = "none"
        self.gesture_change_time = 0
        self.double_jump_window = 1.0  # 1 second window
        
        # Face tilt tracking with better smoothing
        self.face_angles = deque(maxlen=7)
        
        # Performance optimization
        self.frame_skip_counter = 0
        self.process_every_n_frames = 1  # Process every frame for responsiveness
        
    def start_camera(self):
        """Initialize and start the camera with optimized settings"""
        try:
            self.cap = cv2.VideoCapture(0)
            if not self.cap.isOpened():
                print("Warning: Could not open camera for gesture control")
                return False
            
            # Optimized camera properties for gesture detection
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            self.cap.set(cv2.CAP_PROP_FPS, 60)  # Higher FPS for responsiveness
            self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # Minimize latency
            
            self.running = True
            self.thread = threading.Thread(target=self._process_gestures, daemon=True)
            self.thread.start()
            print("Enhanced gesture camera started successfully")
            return True
        except Exception as e:
            print(f"Error starting camera: {e}")
            return False
    
    def stop_camera(self):
        """Stop the camera and cleanup"""
        self.running = False
        if self.thread:
            self.thread.join(timeout=1.0)
        if self.cap:
            self.cap.release()
        print("Gesture camera stopped")
    
    def _calculate_finger_angles(self, landmarks):
        """Calculate finger bend angles for more accurate gesture detection"""
        angles = {}
        
        try:
            # Index finger angle
            mcp = landmarks[5]   # MCP joint
            pip = landmarks[6]   # PIP joint  
            dip = landmarks[7]   # DIP joint
            tip = landmarks[8]   # Fingertip
            
            # Calculate vectors
            v1 = np.array([pip.x - mcp.x, pip.y - mcp.y])
            v2 = np.array([tip.x - dip.x, tip.y - dip.y])
            
            # Calculate angle between vectors
            if np.linalg.norm(v1) > 0 and np.linalg.norm(v2) > 0:
                cos_angle = np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2))
                cos_angle = np.clip(cos_angle, -1.0, 1.0)
                angles['index'] = np.degrees(np.arccos(cos_angle))
            else:
                angles['index'] = 0
                
            # Middle finger angle
            mcp = landmarks[9]
            pip = landmarks[10]
            dip = landmarks[11] 
            tip = landmarks[12]
            
            v1 = np.array([pip.x - mcp.x, pip.y - mcp.y])
            v2 = np.array([tip.x - dip.x, tip.y - dip.y])
            
            if np.linalg.norm(v1) > 0 and np.linalg.norm(v2) > 0:
                cos_angle = np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2))
                cos_angle = np.clip(cos_angle, -1.0, 1.0)
                angles['middle'] = np.degrees(np.arccos(cos_angle))
            else:
                angles['middle'] = 0
                
            # Ring finger angle
            mcp = landmarks[13]
            pip = landmarks[14]
            dip = landmarks[15]
            tip = landmarks[16]
            
            v1 = np.array([pip.x - mcp.x, pip.y - mcp.y])
            v2 = np.array([tip.x - dip.x, tip.y - dip.y])
            
            if np.linalg.norm(v1) > 0 and np.linalg.norm(v2) > 0:
                cos_angle = np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2))
                cos_angle = np.clip(cos_angle, -1.0, 1.0)
                angles['ring'] = np.degrees(np.arccos(cos_angle))
            else:
                angles['ring'] = 0
                
            return angles
        except:
            return {'index': 0, 'middle': 0, 'ring': 0}
    
    def _enhanced_fist_detection(self, landmarks):
        """Enhanced fist detection using multiple criteria"""
        try:
            # Method 1: Fingertip to palm distance
            palm_center = landmarks[0]  # Wrist as palm reference
            
            distances = []
            fingertips = [8, 12, 16, 20]  # Index, middle, ring, pinky tips
            
            for tip_idx in fingertips:
                tip = landmarks[tip_idx]
                distance = math.sqrt((tip.x - palm_center.x)**2 + (tip.y - palm_center.y)**2)
                distances.append(distance)
            
            avg_distance = sum(distances) / len(distances)
            
            # Method 2: Fingertip below knuckle check
            fingers_down = 0
            finger_checks = [
                (8, 5),   # Index tip vs MCP
                (12, 9),  # Middle tip vs MCP  
                (16, 13), # Ring tip vs MCP
                (20, 17)  # Pinky tip vs MCP
            ]
            
            for tip_idx, mcp_idx in finger_checks:
                tip = landmarks[tip_idx]
                mcp = landmarks[mcp_idx]
                if tip.y > mcp.y + 0.02:  # Small threshold for noise
                    fingers_down += 1
            
            # Method 3: Finger angle analysis
            angles = self._calculate_finger_angles(landmarks)
            bent_fingers = sum(1 for angle in angles.values() if angle > 90)
            
            # Combined scoring
            distance_score = 1.0 if avg_distance < 0.12 else 0.0
            position_score = fingers_down / 4.0
            angle_score = bent_fingers / 3.0
            
            # Weighted combination
            fist_confidence = (distance_score * 0.4 + position_score * 0.4 + angle_score * 0.2)
            
            return fist_confidence > 0.6, fist_confidence
            
        except Exception as e:
            return False, 0.0
    
    def _enhanced_palm_detection(self, landmarks):
        """Enhanced palm detection using multiple criteria"""
        try:
            # Method 1: Fingertips extended upward
            fingers_up = 0
            finger_checks = [
                (8, 6),   # Index tip vs PIP
                (12, 10), # Middle tip vs PIP
                (16, 14), # Ring tip vs PIP
                (20, 18)  # Pinky tip vs PIP
            ]
            
            for tip_idx, pip_idx in finger_checks:
                tip = landmarks[tip_idx]
                pip = landmarks[pip_idx]
                if tip.y < pip.y - 0.015:  # Tip significantly above PIP
                    fingers_up += 1
            
            # Method 2: Finger spread analysis
            finger_tips = [landmarks[i] for i in [8, 12, 16, 20]]
            spread_distances = []
            
            for i in range(len(finger_tips) - 1):
                dist = math.sqrt((finger_tips[i].x - finger_tips[i+1].x)**2 + 
                               (finger_tips[i].y - finger_tips[i+1].y)**2)
                spread_distances.append(dist)
            
            avg_spread = sum(spread_distances) / len(spread_distances)
            
            # Method 3: Palm visibility (thumb position)
            thumb_tip = landmarks[4]
            index_mcp = landmarks[5]
            thumb_visible = abs(thumb_tip.x - index_mcp.x) > 0.05
            
            # Combined scoring
            extension_score = fingers_up / 4.0
            spread_score = 1.0 if avg_spread > 0.06 else avg_spread / 0.06
            thumb_score = 1.0 if thumb_visible else 0.5
            
            # Weighted combination
            palm_confidence = (extension_score * 0.5 + spread_score * 0.3 + thumb_score * 0.2)
            
            return palm_confidence > 0.6, palm_confidence
            
        except Exception as e:
            return False, 0.0
    
    def _determine_best_hand(self, hand_results):
        """Select the most visible and stable hand"""
        if not hand_results.multi_hand_landmarks:
            return None, "none"
        
        best_hand = None
        best_handedness = "none"
        best_score = 0
        
        for i, hand_landmarks in enumerate(hand_results.multi_hand_landmarks):
            # Calculate hand visibility score based on landmark spread
            landmarks = hand_landmarks.landmark
            
            # Check if hand is well-spread and visible
            thumb = landmarks[4]
            pinky = landmarks[20]
            hand_width = abs(thumb.x - pinky.x)
            
            # Check for hand stability (less jitter)
            palm_center = landmarks[0]
            stability_score = 1.0  # Could be enhanced with temporal stability
            
            # Visibility score
            visibility_score = min(hand_width * 10, 1.0)  # Normalize to 0-1
            
            total_score = visibility_score * stability_score
            
            if total_score > best_score:
                best_score = total_score
                best_hand = hand_landmarks
                # Get handedness
                if i < len(hand_results.multi_handedness):
                    handedness = hand_results.multi_handedness[i].classification[0].label
                    best_handedness = handedness.lower()
        
        return best_hand, best_handedness
    
    def _detect_enhanced_double_jump(self, current_gesture, confidence):
        """Enhanced double jump detection with timing and confidence"""
        current_time = time.time()
        
        # Only record high-confidence gestures
        if confidence > 0.7 and current_gesture != self.last_confirmed_gesture:
            self.gesture_sequence.append((current_time, current_gesture))
            self.last_confirmed_gesture = current_gesture
            
            # Clean old gestures outside the window
            cutoff_time = current_time - self.double_jump_window
            self.gesture_sequence = deque([
                (t, g) for t, g in self.gesture_sequence if t > cutoff_time
            ], maxlen=10)
            
            # Check for palm -> fist -> palm pattern
            if len(self.gesture_sequence) >= 3:
                # Look for the pattern in recent gestures
                gestures = [g for t, g in self.gesture_sequence]
                
                # Find palm -> fist -> palm sequence
                for i in range(len(gestures) - 2):
                    if (gestures[i] == "palm" and 
                        gestures[i + 1] == "fist" and 
                        gestures[i + 2] == "palm"):
                        
                        # Check timing constraints
                        times = [t for t, g in self.gesture_sequence]
                        if times[i + 2] - times[i] <= self.double_jump_window:
                            # Clear sequence to prevent repeats
                            self.gesture_sequence.clear()
                            return True
        
        return False
    
    def _calculate_face_tilt(self, landmarks):
        """Enhanced face tilt calculation"""
        try:
            # Use multiple reference points for better accuracy
            nose_tip = landmarks[1]
            left_eye = landmarks[33]
            right_eye = landmarks[263]
            left_mouth = landmarks[61]
            right_mouth = landmarks[291]
            
            # Calculate eye line angle
            eye_dx = right_eye.x - left_eye.x
            eye_dy = right_eye.y - left_eye.y
            
            # Calculate mouth line angle  
            mouth_dx = right_mouth.x - left_mouth.x
            mouth_dy = right_mouth.y - left_mouth.y
            
            # Average the angles for better stability
            angles = []
            if abs(eye_dx) > 0.01:
                eye_angle = np.degrees(np.arctan(eye_dy / eye_dx))
                angles.append(eye_angle)
            
            if abs(mouth_dx) > 0.01:
                mouth_angle = np.degrees(np.arctan(mouth_dy / mouth_dx))
                angles.append(mouth_angle)
            
            if angles:
                return sum(angles) / len(angles)
            return 0
            
        except:
            return 0
    
    def _process_gestures(self):
        """Enhanced main processing loop"""
        print("Enhanced gesture processing started")
        
        while self.running and self.cap:
            ret, frame = self.cap.read()
            if not ret:
                time.sleep(0.016)  # ~60 FPS timing
                continue
            
            # Frame optimization
            self.frame_skip_counter += 1
            if self.frame_skip_counter % self.process_every_n_frames != 0:
                continue
            
            # Prepare frame
            frame = cv2.flip(frame, 1)  # Mirror effect
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            
            # Process face with enhanced smoothing
            face_results = self.face_mesh.process(rgb_frame)
            if face_results.multi_face_landmarks:
                face_landmarks = face_results.multi_face_landmarks[0]
                tilt_angle = self._calculate_face_tilt(face_landmarks.landmark)
                
                self.face_angles.append(tilt_angle)
                # Enhanced smoothing with outlier rejection
                sorted_angles = sorted(self.face_angles)
                # Remove extreme values
                if len(sorted_angles) >= 5:
                    trimmed_angles = sorted_angles[1:-1]
                    avg_tilt = sum(trimmed_angles) / len(trimmed_angles)
                else:
                    avg_tilt = sum(self.face_angles) / len(self.face_angles)
                
                # More responsive thresholds
                if avg_tilt > 2.5:
                    self.face_tilt_direction = 1
                elif avg_tilt < -2.5:
                    self.face_tilt_direction = -1
                else:
                    self.face_tilt_direction = 0
            
            # Enhanced hand processing
            hand_results = self.hands.process(rgb_frame)
            
            # Select best hand
            best_hand, handedness = self._determine_best_hand(hand_results)
            
            current_gesture = "none"
            gesture_confidence = 0.0
            
            if best_hand:
                self.active_hand = handedness
                landmarks = best_hand.landmark
                
                # Enhanced gesture detection
                is_fist, fist_confidence = self._enhanced_fist_detection(landmarks)
                is_palm, palm_confidence = self._enhanced_palm_detection(landmarks)
                
                # Determine gesture with confidence
                if is_fist and fist_confidence > palm_confidence:
                    current_gesture = "fist"
                    gesture_confidence = fist_confidence
                elif is_palm and palm_confidence > fist_confidence:
                    current_gesture = "palm"
                    gesture_confidence = palm_confidence
            else:
                self.active_hand = "none"
            
            # Apply gesture smoothing
            self.gesture_history.append((current_gesture, gesture_confidence))
            
            # Determine stable gesture using confidence-weighted voting
            if len(self.gesture_history) >= 3:
                gesture_votes = {}
                total_confidence = 0
                
                for gesture, confidence in self.gesture_history:
                    if gesture not in gesture_votes:
                        gesture_votes[gesture] = 0
                    gesture_votes[gesture] += confidence
                    total_confidence += confidence
                
                # Select gesture with highest confidence sum
                if total_confidence > 0:
                    stable_gesture = max(gesture_votes, key=gesture_votes.get)
                    stable_confidence = gesture_votes[stable_gesture] / len(self.gesture_history)
                    
                    if stable_confidence > self.gesture_confidence_threshold:
                        self.current_hand_gesture = stable_gesture
                        self.gesture_confidence = stable_confidence
                    else:
                        self.current_hand_gesture = "none"
                        self.gesture_confidence = 0.0
            
            # Enhanced jump command generation
            if self.current_hand_gesture == "fist" and self.gesture_confidence > 0.7:
                self.jump_command = "normal"
            elif self.current_hand_gesture == "palm":
                if self._detect_enhanced_double_jump(self.current_hand_gesture, self.gesture_confidence):
                    self.jump_command = "double"
                elif self.gesture_confidence > 0.8:
                    self.jump_command = "high"
            else:
                # Only clear jump command if confidence is very low
                if self.gesture_confidence < 0.3:
                    self.jump_command = "none"
            
            time.sleep(0.016)  # ~60 FPS
    
    def get_face_movement(self):
        """Get current face tilt direction"""
        return self.face_tilt_direction
    
    def get_jump_command(self):
        """Get and consume jump command"""
        command = self.jump_command
        if command != "none":
            self.jump_command = "none"
        return command
    
    def get_current_hand_gesture(self):
        """Get current hand gesture with confidence"""
        return self.current_hand_gesture
    
    def get_status(self):
        """Get detailed status"""
        return {
            'face_tilt': self.face_tilt_direction,
            'hand_gesture': self.current_hand_gesture,
            'gesture_confidence': self.gesture_confidence,
            'active_hand': self.active_hand,
            'jump_command': self.jump_command,
            'running': self.running
        }


class EnhancedGestureController:
    """Enhanced gesture controller wrapper with improved responsiveness"""
    def __init__(self):
        self.gesture_controller = GestureController()
        self.enabled = False
        
        # Enhanced movement smoothing
        self.movement_history = deque(maxlen=3)
        
        # Responsive jump system
        self.jump_cooldown = 0
        self.min_jump_cooldown = 8  # Reduced for faster response
        
        # Performance tracking
        self.last_update_time = time.time()
        
    def start(self):
        """Start enhanced gesture control"""
        if self.gesture_controller.start_camera():
            self.enabled = True
            print("Enhanced Gesture Control activated!")
            return True
        else:
            print("Could not activate enhanced gesture control")
            return False
    
    def stop(self):
        """Stop gesture control"""
        self.gesture_controller.stop_camera()
        self.enabled = False
        print("Enhanced gesture control deactivated!")
    
    def get_controls(self):
        """Get current control state with enhanced responsiveness"""
        if not self.enabled:
            return {
                'movement': 0,
                'jump': False,
                'jump_type': 'normal',
                'gesture_info': {
                    'face_tilt': 0,
                    'hand_gesture': 'none',
                    'gesture_confidence': 0.0,
                    'active_hand': 'none',
                    'status': 'disabled'
                }
            }
        
        # Update timing
        current_time = time.time()
        dt = current_time - self.last_update_time
        self.last_update_time = current_time
        
        # Update jump cooldown
        if self.jump_cooldown > 0:
            self.jump_cooldown -= 1
        
        # Enhanced face movement with responsive smoothing
        face_movement = self.gesture_controller.get_face_movement()
        self.movement_history.append(face_movement)
        
        # Use immediate response for face movement (it's already stable)
        movement = face_movement
        
        # Enhanced jump processing
        jump_command = self.gesture_controller.get_jump_command()
        jump_triggered = False
        jump_type = 'normal'
        
        # Process jump with minimal cooldown for responsiveness
        if jump_command != "none" and self.jump_cooldown == 0:
            jump_triggered = True
            jump_type = jump_command
            
            # Adaptive cooldown based on jump type
            if jump_command == "double":
                self.jump_cooldown = self.min_jump_cooldown + 5  # Longer for double jump
            else:
                self.jump_cooldown = self.min_jump_cooldown
        
        # Get detailed status
        status = self.gesture_controller.get_status()
        
        return {
            'movement': movement,
            'jump': jump_triggered,
            'jump_type': jump_type,
            'gesture_info': {
                'face_tilt': status['face_tilt'],
                'hand_gesture': status['hand_gesture'],
                'gesture_confidence': status.get('gesture_confidence', 0.0),
                'active_hand': status.get('active_hand', 'none'),
                'status': 'active' if self.enabled else 'disabled'
            }
        }
    
    def cleanup(self):
        """Cleanup resources"""
        if self.enabled:
            self.stop()