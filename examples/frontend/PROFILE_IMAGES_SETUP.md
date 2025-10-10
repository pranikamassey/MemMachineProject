# Profile Images Setup Guide

## Changes Made

I've updated the frontend to display profile images for both the User and Agent in the chat interface.

---

## CSS Changes

Updated the `.dot` class styling in `app.py`:

```css
.dot { 
  width: 32px;           /* Increased from 22px */
  height: 32px;          /* Increased from 22px */
  border-radius: 50%; 
  background: #d9d9d9; 
  display: inline-block;
  background-size: cover;      /* NEW - Ensures image covers circle */
  background-position: center; /* NEW - Centers the image */
  border: 2px solid #fff;      /* NEW - White border around image */
  box-shadow: 0 2px 4px rgba(0,0,0,0.1); /* NEW - Subtle shadow */
}
```

Added CSS classes for User and Agent:
```css
.dot.user { background-image: url('assets/img/jing.jpg'); }
.dot.agent { background-image: url('assets/img/mascot.jpg'); }
```

---

## HTML Changes

Updated the badge elements to include CSS classes:

**User Badge:**
```html
<span class="dot user"></span>  <!-- Added 'user' class -->
```

**Agent Badge:**
```html
<span class="dot agent"></span>  <!-- Added 'agent' class -->
```

---

## Directory Structure Created

```
MemMachineProject/examples/frontend/
└── assets/
    ├── img/              ← NEW DIRECTORY
    │   ├── jing.jpg      ← Place user image here
    │   └── mascot.jpg    ← Place agent image here
    ├── memmachine_logo.png
    └── memverge_logo.png
```

---

## Next Steps

### 1. Add Your Images

Place your image files in the `assets/img/` directory:

- **User Image**: `MemMachineProject/examples/frontend/assets/img/jing.jpg`
- **Agent Image**: `MemMachineProject/examples/frontend/assets/img/mascot.jpg`

### 2. Image Requirements

**Recommended Specifications:**
- Format: JPG, PNG, or WebP
- Size: At least 64x64 pixels (will be displayed at 32x32)
- Aspect Ratio: Square (1:1) for best results
- File Size: Keep under 100KB for fast loading

### 3. Image Tips

- **Square images work best** - They'll fit perfectly in the circular frames
- **Face-centered** - Make sure the face/subject is centered for proper cropping
- **Good contrast** - Images with clear subjects show up better in small circles
- **Transparent backgrounds** - PNG with transparency can create nice effects

### 4. Alternative Image Formats

If you want to use different image formats, update the CSS in `app.py`:

```css
/* For PNG images */
.dot.user { background-image: url('assets/img/jing.png'); }
.dot.agent { background-image: url('assets/img/mascot.png'); }

/* For WebP images */
.dot.user { background-image: url('assets/img/jing.webp'); }
.dot.agent { background-image: url('assets/img/mascot.webp'); }
```

---

## Testing

After adding your images:

1. Stop the Streamlit server (Ctrl+C)
2. Restart: `streamlit run MemMachineProject/examples/frontend/app.py`
3. Start chatting to see the profile images appear in the circles

---

## Fallback Behavior

If images are missing or fail to load:
- The circles will display with the default gray background (`#d9d9d9`)
- No error will be shown to users
- The chat interface will continue to work normally

---

## Customization Options

### Adjust Circle Size
```css
.dot { 
  width: 40px;   /* Increase for larger circles */
  height: 40px;
}
```

### Change Border Color
```css
.dot { 
  border: 2px solid #4CAF50;  /* Green border */
}
```

### Add Hover Effect
```css
.dot:hover {
  transform: scale(1.1);
  transition: transform 0.2s ease;
}
```

### Different Images Per User
Currently uses the same user image for all users. To customize per user, you would need to:
1. Pass the `persona_name` to the rendering function
2. Create conditional CSS or inline styles
3. Store multiple user images

---

## Current Status

✅ CSS updated with image support  
✅ HTML elements updated with proper classes  
✅ Directory structure created (`assets/img/`)  
⏳ **ACTION REQUIRED**: Add `jing.jpg` and `mascot.jpg` to `assets/img/`  

Once you add the images, the profile pictures will appear automatically!

