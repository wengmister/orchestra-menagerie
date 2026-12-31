# Glossary

Short explanations of the music terms in these guides and of the names this project uses.
For simulation terms, see the [MuJoCo documentation](https://mujoco.readthedocs.io/en/stable/overview.html).

[Pitch and sound](#pitch-and-sound) · [Strings and bows](#strings-and-bows) · [Brass](#brass) · [Woodwinds](#woodwinds) · [Harp and keyboards](#harp-and-keyboards) · [Percussion](#percussion) · [Names in this project](#names-in-this-project)

## Pitch and sound

| Term | Meaning |
| --- | --- |
| Note names such as D4 or C♯4 | The letter gives the note and the number its octave. C4 is middle C on the piano, and A4 is 440 Hz. |
| Semitone | The step between neighboring piano keys. It changes the frequency by about 6%. |
| Cent | 1/100 of a semitone, or about 0.06% in frequency. |
| Fourth, fifth, octave, twelfth | 5, 7, 12 and 19 semitones. An octave doubles the frequency and a twelfth triples it. |
| Partials, harmonics | The single frequencies that make up a note. Harmonics are whole multiples of the lowest one, the fundamental. |
| Written and sounding pitch | Some instruments sound a different note than their sheet music shows. A written D4 on a B-flat trumpet sounds as C4. |
| Attack, decay | How a note starts, and how it dies away. |
| Dynamic | How loudly a note is played. |
| Vibrato | A small, regular swing in pitch. Its width is the distance between the highest and lowest pitch. |
| Trill | A fast change back and forth between two notes. |

## Strings and bows

| Term | Meaning |
| --- | --- |
| Nut | The ridge at the peg end of the fingerboard where the vibrating part of the string begins. |
| Bridge | The upright piece on the body where the vibrating part ends. The bow plays near it. |
| Fingerboard, or board | The long strip under the strings. |
| Open string | A string that no finger presses. |
| Stopped string | A string that a finger presses onto the fingerboard. This shortens the vibrating part and raises the pitch. |
| Speaking length | The length of string that vibrates. For an open string, it runs from nut to bridge. |
| First position, high positions | Where the left hand plays. First position is next to the nut, and high positions are closer to the bridge. |
| Action | The height of the strings above the bridge end of the fingerboard. |
| Relief | A shallow hollow along the fingerboard. |
| Pegs, scroll, tailpiece | Tuning pegs, the carved end of the neck, and the piece that anchors the strings on the body. |
| Endpin | The spike that supports a cello, a double bass or a large woodwind on the floor. |
| Frog, head | The block at the hand end of the bow, and the other end. |
| Ribbon | The flat band of bow hair. |
| Swing weight | The moment of inertia of the bow about the frog end of the hair. |
| Stick-slip | How a bow drives a string. The hair drags the string along until it slips back, once per vibration. |

## Brass

| Term | Meaning |
| --- | --- |
| Bell, rim | The wide open end of the tube, and its edge. A mouthpiece also has a rim, where the lips rest. |
| Cup | The hollow part of the mouthpiece. |
| Leadpipe | The tube that carries the mouthpiece. |
| Valve, piston, rotor | A valve adds a loop of tubing and lowers the pitch. A piston moves up and down, and a rotor turns. |
| Third valve slide | A movable part of the trumpet's third loop. Pulling it out lowers notes that are otherwise too high. |
| U-bend | A curved piece of tubing. Players call it a bow or a crook. These guides avoid “bow” here because of the violin bows. |
| F and B-flat sides | The two sets of tubing in a double horn. The thumb lever switches between them. |
| F attachment, trigger | Extra tubing on a trombone, and the thumb lever that opens it. |
| Handslide | The long outer slide of a trombone. |
| Stocking | The slightly thicker end of the inner slide tube, on which the handslide runs. |

## Woodwinds

| Term | Meaning |
| --- | --- |
| Tone hole, pad | A hole in the tube, and the cushion that closes it. |
| Touch | The part of a key that a finger presses. |
| Register | A range of notes. The same fingers can play the next higher range when the air column vibrates differently. |
| Register vent, register key | A small hole that shifts the instrument to a higher register, and the key that opens it. |
| Trill key | An extra key for fast changes between two notes. |
| Throat notes | The highest notes of the clarinet's low register, with keys near the top of the instrument. |
| Cross fingering | A fingering that leaves a hole open above closed ones. |
| Reed, jet | What starts the sound. A thin blade of cane vibrates, or a stream of air from the lips crosses an edge. |
| Bocal | The thin curved tube between the reed and the body. |
| Long joint, boot | Two sections of a bassoon. The boot is at the bottom, where the tube turns back up. |
| Ferrule, collar | A metal ring around a joint of the tube. |
| Lip plate | The plate on a flute or piccolo where the lower lip rests. |

## Harp and keyboards

| Term | Meaning |
| --- | --- |
| Dip | How far a key goes down. |
| Blow | How far the hammer travels to the string. |
| Downweight | The weight that just starts to push a key down. |
| Escapement | The mechanism that releases the hammer just before it reaches the string, so that it flies the rest of the way. |
| Damper, sustain pedal | The felt that silences a string when its key comes up, and the pedal that keeps all dampers lifted. |
| Strike point | Where the hammer hits the string, as a fraction of the string's length. |
| Break | Where the strings change type, for example from bass strings to the others. |

## Percussion

| Term | Meaning |
| --- | --- |
| Batter head, resonant head | The drumhead that is struck, and the one on the other side. |
| Snare wires, strainer | Wires that rattle against the lower head of a snare drum, and the lever that presses them on or lets them drop. |
| Mode | A pattern in which a surface vibrates at one frequency. |
| Mode numbers such as (0,1) | The number of straight lines and of circles that stay still. On a drumhead the edge counts as a circle, and on a cymbal it does not. |
| Quality factor, Q | How long something rings. A higher value means a slower decay. |

## Names in this project

| Name | Meaning |
| --- | --- |
| Catalog model | A model in the [`models`](../models) folder with its default settings. |
| Full, intermediate and training strings | [Three versions of the bowed strings](mechanics.md#choosing-bowed-strings), from most detailed to fastest. |
| Full-key woodwinds | [Variants](full_keys.md) with 10 to 18 keys instead of seven. |
| Native and listening response | [Two settings of the sound engine](audio.md#rules-for-every-instrument). `native` is the raw simulation, and `listening` shapes it for playback. |
| Acoustic stop | [The finger position to pass to the sound engine](mechanics.md#press-and-pull-a-string) so that it hears a stretched string at the right pitch. |
| Preview | The `scene.xml` of a model, with lights, a camera and no gravity. |
