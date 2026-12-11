
# Q4: Shift Hi

When receiving a message through The Oracle, the recipient receives one word at a time. The words are often difficult to interpret until the word "Hi" appears. Once "Hi" is received, the words must be rearranged, starting with the word immediately after "Hi" and continuing to the end of the message. Then, continue from the beginning of the message up to the word before "Hi".

In the year 2199, the sixth-generation Noey receives a message from The Oracle and wants to decode it. Therefore, Noey wants to install a word-rearranging program called Shift Hi into their brain.

## Instructions

Write a program called Shift Hi to decode The Oracle's message by rearranging the words.

### Input

The program receives one word at a time and stops when it encounters the word "Noe". The word "Noe" **must not** be included in the message.

### Output

The program displays the message after rearranging the words.

## Examples

### Case 1

Input

```plaintext
a
beginning
has
an
end
Hi
Everything
that
has
Noe
```

Output

```plaintext
Everything that has a beginning has an end
```

### Case 2

Input

```plaintext
no
spoon
Hi
There
is
Noe
```

Output

```plaintext
There is no spoon
```

### Case 3

Input

```plaintext
Not
all
those
who
wander
are
lost;
The
old
that
is
strong
does
not
wither,
Deep
roots
are
not
reached
by
the
frost.
Hi
All
that
is
gold
does
not
glitter,
Noe
```

Output

```plaintext
All that is gold does not glitter, Not all those who wander are lost; The old that is strong does not wither, Deep roots are not reached by the frost.
```

*Okay, this is not from The Matrix, but it's a shame that you probably don't know this poem.*

### Case 4

Input

```plaintext
Fear,
doubt,
and
disbelief.
Free
your
mind.
Hi
You
have
to
let
it
all
go,
Neo.
Noe
```

Output

```plaintext
You have to let it all go, Neo. Fear, doubt, and disbelief. Free your mind.
```
