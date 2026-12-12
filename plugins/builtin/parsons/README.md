# Parsons problem

Shows lines in a stable shuffled order (a hash of the item id). The learner adds lines to the solution, moves them by drag, and sets the indent of each line when `indent` is true.

The answer lists the lines of the solution in order with their indent, and the distractor line ids. A distractor in the input lowers the score: the grade is the longest common subsequence of lines divided by the larger of the two lengths. With `indent` false, indents do not count.
