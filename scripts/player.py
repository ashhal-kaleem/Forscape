import pygame
import sys, os
from gesture_control import EnhancedGestureController

# Initialize pygame
pygame.init()

# Screen dimensions
screen_width = 1000
screen_height = 700

# Create the screen object
screen = pygame.display.set_mode((screen_width, screen_height))

def resource_path(relative_path):
    """ Get the absolute path to a resource, works for dev and for PyInstaller. """
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except AttributeError:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

# Define Player class
class Player:
    def __init__(self, x, y):
        # Initialize enhanced gesture controller
        self.gesture_controller = EnhancedGestureController()
        self.gesture_control_enabled = False
        
        # Enhanced movement states
        self.dash_speed = 8  # Speed during power dash
        self.dash_duration = 0  # Current dash duration
        self.max_dash_duration = 20  # Maximum dash frames (about 1/3 second)
        self.is_dashing = False
        self.dash_cooldown = 0
        self.max_dash_cooldown = 180  # 3 seconds at 60 FPS
        
        # Crouch state
        self.is_crouching = False
        self.crouch_height_reduction = 0.6  # Reduce height by 40%
        
        # Enhanced jump system
        self.high_jump_force = -20  # Stronger jump for high jump
        self.normal_jump_force = -17
        self.low_jump_force = -14   # Weaker jump for low jump
        self.double_jump_force = -25  # Extra strong for double jump
        
        # Movement smoothing for gesture control
        self.movement_smoothing = 0.8
        self.current_movement = 0
        
        self.reset(x, y)

    def enable_gesture_control(self):
        """Enable enhanced gesture control"""
        if self.gesture_controller.start():
            self.gesture_control_enabled = True
            return True
        return False

    def disable_gesture_control(self):
        """Disable gesture control"""
        self.gesture_controller.stop()
        self.gesture_control_enabled = False

    def toggle_gesture_control(self):
        """Toggle gesture control on/off"""
        if self.gesture_control_enabled:
            self.disable_gesture_control()
            return False
        else:
            return self.enable_gesture_control()

    def update(self, game_over, world, blob_group, lava_group, exit_group, platform_group, game_over_fx, font, screen_width, screen_height, col_thresh=20):
        dx = 0
        dy = 0
        walk_speed = 3
        walk_cooldown = 3
        gravity = 1.01
        max_fall_speed = 10
        max_jumps = 2

        if game_over == 0:
            # Get keyboard input
            key = pygame.key.get_pressed()
            
            # Get enhanced gesture control input
            gesture_controls = self.gesture_controller.get_controls()

            # Update dash cooldown
            if self.dash_cooldown > 0:
                self.dash_cooldown -= 1

            # Handle crouching (keyboard only for now)
            self.is_crouching = key[pygame.K_DOWN]

            # Combine keyboard and gesture controls for jumping
            keyboard_jump = key[pygame.K_SPACE]
            gesture_jump = gesture_controls['jump']

            # Enhanced jump logic with different jump types
            if (keyboard_jump or gesture_jump) and self.jumps_left > 0 and not self.jumped:
                jump_force = self.normal_jump_force
                
                # Apply different jump forces based on gesture type
                if gesture_controls['jump_type'] == 'high':
                    jump_force = self.high_jump_force
                    self.jumps_left -= 1
                elif gesture_controls['jump_type'] == 'double':
                    # Special double jump - use both jumps for extra height
                    jump_force = self.double_jump_force
                    self.jumps_left = 0  # Use both jumps
                    self.double_jump_animating = True
                elif gesture_controls['jump_type'] == 'normal':
                    if gesture_jump:  # Gesture-based normal jump
                        jump_force = self.normal_jump_force
                        self.jumps_left -= 1
                    else:  # Keyboard jump logic
                        if self.jumps_left == 2:  # First jump
                            jump_force = self.normal_jump_force
                        elif self.jumps_left == 1:  # Second jump
                            jump_force = -15
                            self.double_jump_animating = True
                        self.jumps_left -= 1
                else:
                    # Default keyboard jump logic
                    if self.jumps_left == 2:  # First jump
                        jump_force = self.normal_jump_force
                    elif self.jumps_left == 1:  # Second jump
                        jump_force = -15
                        self.double_jump_animating = True
                    self.jumps_left -= 1

                self.vel_y = jump_force
                self.jumped = True
                
            if not keyboard_jump and not gesture_jump:
                self.jumped = False

            # Enhanced horizontal movement with gesture control
            keyboard_left = key[pygame.K_LEFT]
            keyboard_right = key[pygame.K_RIGHT]
            
            # Get gesture movement (face tilt)
            gesture_movement = gesture_controls['movement']
            
            # Apply smoothing to gesture movement - simpler approach
            if gesture_movement != 0:
                self.current_movement = gesture_movement  # Direct assignment for responsiveness
            else:
                self.current_movement *= 0.8  # Quick decay when no gesture
            
            # Simple threshold for movement
            gesture_left = gesture_movement == -1
            gesture_right = gesture_movement == 1
            
            # Determine movement speed (normal speed for now)
            current_speed = walk_speed
            
            if keyboard_left or gesture_left:
                dx -= current_speed
                self.counter += 1
                self.direction = -1
            if keyboard_right or gesture_right:
                dx += current_speed
                self.counter += 1
                self.direction = 1
            if not (keyboard_left or gesture_left) and not (keyboard_right or gesture_right):
                # If player is not moving, show idle animation
                self.counter = 0
                self.index = 0
                self.idle_counter += 1
                if self.idle_counter > walk_cooldown:
                    self.idle_counter = 0
                    self.idle_index += 1
                    if self.idle_index >= len(self.idle_images_right):
                        self.idle_index = 0
                    self.image = self.idle_images_right[self.idle_index] if self.direction == 1 else self.idle_images_left[self.idle_index]
            else:
                self.idle_index = 0
                self.idle_counter = 0

            # Handle running animation
            if self.counter > walk_cooldown:
                self.counter = 0
                self.index += 1
                if self.index >= len(self.images_right):
                    self.index = 0
                self.image = self.images_right[self.index] if self.direction == 1 else self.images_left[self.index]

            # Apply crouching effect (reduce collision height)
            original_height = self.height
            if self.is_crouching:
                self.height = int(original_height * self.crouch_height_reduction)
                # Adjust rect position to keep player on ground
                self.rect.y = self.rect.bottom - self.height

            # Add gravity and cap the falling speed
            self.vel_y += gravity
            if self.vel_y > max_fall_speed:
                self.vel_y = max_fall_speed
            dy += self.vel_y

            # Check for collision with tiles
            self.in_air = True
            for tile in world.tile_list:
                # x direction
                if tile[1].colliderect(self.rect.x + dx, self.rect.y, self.width, self.height):
                    dx = 0
                # y direction
                if tile[1].colliderect(self.rect.x, self.rect.y + dy, self.width, self.height):
                    if self.vel_y < 0:
                        dy = tile[1].bottom - self.rect.top
                        self.vel_y = 0
                    elif self.vel_y >= 0:
                        dy = tile[1].top - self.rect.bottom
                        self.vel_y = 0
                        self.in_air = False
                        self.jumps_left = max_jumps
                        self.double_jump_animating = False

            # Restore original height if not crouching
            if not self.is_crouching and self.height != original_height:
                self.height = original_height

            # Collision with enemies, lava, etc.
            if pygame.sprite.spritecollide(self, blob_group, False):
                game_over = -1
                game_over_fx.play()
            if pygame.sprite.spritecollide(self, lava_group, False):
                game_over = -1
                game_over_fx.play()
            if pygame.sprite.spritecollide(self, exit_group, False):
                game_over = 1

            # Prevent falling off the screen
            if self.rect.bottom + dy >= screen_height:
                self.rect.bottom = screen_height
                self.vel_y = 0
                self.in_air = False
                self.jumps_left = max_jumps

            # Prevent going off-screen horizontally
            if self.rect.left + dx < 0:
                dx = -self.rect.left
            if self.rect.right + dx > screen_width:
                dx = screen_width - self.rect.right

            # Handle double jump animation
            if self.double_jump_animating:
                self.double_jump_counter += 1
                if self.double_jump_counter > walk_cooldown:
                    self.double_jump_counter = 0
                    self.double_jump_index += 1
                    if self.double_jump_index >= len(self.double_jump_images_right):
                        self.double_jump_index = 0
                    self.image = self.double_jump_images_right[self.double_jump_index] if self.direction == 1 else self.double_jump_images_left[self.double_jump_index]

            # Update player position
            self.rect.x += dx
            self.rect.y += dy

        elif game_over == -1:
            self.image = self.dead_image

            # Move towards x = 340, y = 100
            target_x = 340
            target_y = 100
            speed = 5

            # Move in the x direction
            if self.rect.x < target_x:
                self.rect.x += min(speed, target_x - self.rect.x)
            elif self.rect.x > target_x:
                self.rect.x -= min(speed, self.rect.x - target_x)

            # Move in the y direction
            if self.rect.y > target_y:
                self.rect.y -= min(speed, self.rect.y - target_y)

        screen.blit(self.image, self.rect)
        
        # Enhanced status display
        self._draw_status_display(screen, screen_height, gesture_controls)
        
        return game_over

    def _draw_status_display(self, screen, screen_height, gesture_controls):
        """Draw enhanced status display with gesture information"""
        font_small = pygame.font.SysFont('Arial', 18)
        font_tiny = pygame.font.SysFont('Arial', 14)
        
        y_offset = screen_height - 160
        
        # Gesture control status
        if self.gesture_control_enabled:
            status_text = "Gesture Control: ON"
            color = (0, 255, 0)  # Green
        else:
            status_text = "Gesture Control: OFF"
            color = (255, 0, 0)  # Red
        
        text_surface = font_small.render(status_text, True, color)
        screen.blit(text_surface, (10, y_offset))
        
        if self.gesture_control_enabled:
            gesture_info = gesture_controls['gesture_info']
            
            # Face tilt status with direction indicator
            tilt_direction = "Center"
            tilt_color = (255, 255, 255)
            if gesture_info['face_tilt'] < 0:
                tilt_direction = "Left"
                tilt_color = (100, 255, 100)  # Green for left
            elif gesture_info['face_tilt'] > 0:
                tilt_direction = "Right"
                tilt_color = (255, 100, 100)  # Red for right
            
            tilt_text = f"Face: {tilt_direction}"
            tilt_surface = font_tiny.render(tilt_text, True, tilt_color)
            screen.blit(tilt_surface, (10, y_offset + 25))
            
            # Enhanced hand gesture status with confidence and active hand
            hand_gesture = gesture_info['hand_gesture']
            confidence = gesture_info.get('gesture_confidence', 0.0)
            active_hand = gesture_info.get('active_hand', 'none')
            
            hand_color = (255, 255, 255)
            if hand_gesture == 'palm':
                hand_color = (100, 255, 255)  # Cyan for palm
            elif hand_gesture == 'fist':
                hand_color = (255, 255, 100)  # Yellow for fist
            
            if active_hand != 'none':
                hand_text = f"{active_hand.title()}: {hand_gesture} ({confidence:.1f})"
            else:
                hand_text = f"Hand: {hand_gesture}"
            
            hand_surface = font_tiny.render(hand_text, True, hand_color)
            screen.blit(hand_surface, (10, y_offset + 45))
            
            # Jump type indicator with enhanced feedback
            if gesture_controls['jump']:
                jump_type = gesture_controls['jump_type']
                jump_color = (255, 200, 100)
                if jump_type == 'double':
                    jump_color = (255, 100, 255)  # Magenta for double jump
                elif jump_type == 'high':
                    jump_color = (100, 255, 100)  # Green for high jump
                
                jump_text = f"Jump: {jump_type.upper()}"
                jump_surface = font_tiny.render(jump_text, True, jump_color)
                screen.blit(jump_surface, (10, y_offset + 65))
            
            # Crouch indicator
            if self.is_crouching:
                crouch_text = "Crouching"
                crouch_surface = font_tiny.render(crouch_text, True, (100, 200, 255))
                screen.blit(crouch_surface, (10, y_offset + 85))
            
            # Connection status indicator
            if gesture_info['status'] == 'active':
                status_indicator = "●"  # Solid circle for active
                status_color = (0, 255, 0)
            else:
                status_indicator = "○"  # Empty circle for inactive
                status_color = (255, 0, 0)
            
            status_surface = font_tiny.render(f"Camera {status_indicator}", True, status_color)
            screen.blit(status_surface, (10, y_offset + 105))

    def reset(self, x, y):
        self.images_right = []
        self.images_left = []
        self.idle_images_right = []
        self.idle_images_left = []
        self.double_jump_images_right = []
        self.double_jump_images_left = []
        self.index = 0
        self.idle_index = 0
        self.counter = 0
        self.idle_counter = 0
        self.double_jump_index = 0
        self.double_jump_counter = 0
        self.double_jump_animating = False

        # Reset enhanced states
        self.is_dashing = False
        self.dash_duration = 0
        self.dash_cooldown = 0
        self.is_crouching = False
        self.current_movement = 0

        # Load running sprite sheet (8 frames)
        run_sprite_sheet = pygame.image.load(resource_path('assets/img/character/run2.png'))
        frame_width = 32
        frame_height = 32
        scale_width = 49
        scale_height = 53

        # Load running animation frames
        for num in range(8):
            img_right = run_sprite_sheet.subsurface((num * frame_width, 0, frame_width, frame_height))
            img_right = pygame.transform.scale(img_right, (scale_width, scale_height))
            img_left = pygame.transform.flip(img_right, True, False)
            self.images_right.append(img_right)
            self.images_left.append(img_left)

        # Load idle sprite sheet (11 frames)
        idle_sprite_sheet = pygame.image.load(resource_path('assets/img/character/idle.png'))
        for num in range(11):
            img_idle_right = idle_sprite_sheet.subsurface((num * frame_width, 0, frame_width, frame_height))
            img_idle_right = pygame.transform.scale(img_idle_right, (scale_width, scale_height))
            img_idle_left = pygame.transform.flip(img_idle_right, True, False)
            self.idle_images_right.append(img_idle_right)
            self.idle_images_left.append(img_idle_left)

        # Load double jump sprite sheet (6 frames)
        double_jump_sprite_sheet = pygame.image.load(resource_path('assets/img/character/double_jump.png'))
        for num in range(6):
            img_double_jump_right = double_jump_sprite_sheet.subsurface((num * frame_width, 0, frame_width, frame_height))
            img_double_jump_right = pygame.transform.scale(img_double_jump_right, (scale_width, scale_height))
            img_double_jump_left = pygame.transform.flip(img_double_jump_right, True, False)
            self.double_jump_images_right.append(img_double_jump_right)
            self.double_jump_images_left.append(img_double_jump_left)

        self.dead_image = pygame.image.load(resource_path('assets/img/lost_img.png'))
        self.image = self.images_right[self.index]
        self.rect = self.image.get_rect()
        self.rect.x = x
        self.rect.y = y
        self.width = self.image.get_width()
        self.height = self.image.get_height()
        self.vel_y = 0
        self.jumped = False
        self.direction = 0
        self.in_air = True
        self.jumps_left = 2

    def cleanup(self):
        """Clean up resources when the player is destroyed"""
        if self.gesture_control_enabled:
            self.disable_gesture_control()
        self.gesture_controller.cleanup()