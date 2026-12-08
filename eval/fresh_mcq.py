"""60 fresh multiple-choice questions, written for evaluation only (not in any training file).

Each entry: (topic, question, correct option, [three wrong options], one-line explanation).
Correct answers are spread evenly over A/B/C/D (15 each) with a fixed seed.
run: python eval/fresh_mcq.py  -> eval/fresh_mcq.jsonl
"""
import json, os, random

Q = [
 ("Arrays", "What is the time complexity of reading arr[i] from an array?", "O(1)", ["O(n)", "O(log n)", "O(n log n)"], "Arrays allow direct indexing by address arithmetic."),
 ("Arrays", "What is the worst-case time to insert an element at the beginning of an array of n elements?", "O(n)", ["O(1)", "O(log n)", "O(n^2)"], "Every existing element has to shift one place right."),
 ("Arrays", "A dynamic array doubles its capacity when full. What is the amortized cost of an append?", "O(1)", ["O(n)", "O(log n)", "O(sqrt n)"], "Copies happen rarely enough that the total cost over n appends is O(n)."),
 ("Arrays", "What does Kadane's algorithm compute?", "The maximum subarray sum", ["The longest increasing subsequence", "The k-th smallest element", "The majority element"], "It tracks the best sum of a subarray ending at each position."),
 ("Two Pointers", "Finding a pair with a given sum in a sorted array using two pointers takes:", "O(n)", ["O(n^2)", "O(n log n)", "O(log n)"], "Each step moves one pointer, so at most n steps."),
 ("Strings", "Which approach checks whether two strings are anagrams in O(n) time?", "Counting character frequencies with a hash map or array", ["Pushing both strings onto a stack", "Inserting characters into a BST", "Comparing them with a queue"], "Equal frequency counts mean the strings are anagrams."),
 ("Strings", "What is the time complexity of KMP pattern matching for a text of length n and pattern of length m?", "O(n + m)", ["O(n * m)", "O(n log m)", "O(m^2)"], "The prefix table takes O(m) and the scan never moves backwards in the text."),
 ("Linked Lists", "Floyd's cycle detection algorithm works by:", "Moving two pointers at different speeds", ["Using one pointer and a stack", "Hashing only the node values", "Measuring the recursion depth"], "If there is a cycle, the fast pointer eventually meets the slow one."),
 ("Linked Lists", "Given a pointer to the previous node, deleting a node from a singly linked list takes:", "O(1)", ["O(n)", "O(log n)", "O(n^2)"], "Only the previous node's next pointer changes."),
 ("Linked Lists", "What is the main advantage of a doubly linked list over a singly linked list?", "It can be traversed in both directions", ["It uses less memory", "It gives O(1) random access", "It never contains null pointers"], "Each node stores a pointer to the previous node too."),
 ("Linked Lists", "How do you find the middle of a singly linked list in one pass?", "Slow and fast pointers", ["Binary search on the list", "Sort the list first", "A stack of size one"], "When the fast pointer reaches the end, the slow one is at the middle."),
 ("Stacks", "Convert (A + B) * (C - D) to postfix.", "A B + C D - *", ["A B C D + - *", "A B + C * D -", "A + B C - D *"], "Each bracket becomes its own postfix group, then * joins them."),
 ("Stacks", "What is the value of the postfix expression 2 3 4 * + ?", "14", ["20", "24", "9"], "3 * 4 = 12, then 2 + 12 = 14."),
 ("Stacks", "Which of these uses a stack?", "Managing function calls during recursion", ["Breadth-first search", "Level-order traversal of a tree", "Round-robin CPU scheduling"], "Each call frame is pushed and popped in LIFO order."),
 ("Stacks", "Push 1, push 2, push 3, pop, push 4, pop, pop. In what order are elements popped?", "3, 4, 2", ["3, 2, 4", "4, 3, 2", "2, 4, 3"], "Pop removes 3, then 4 after it is pushed, then 2."),
 ("Queues", "A circular queue in an array of size n keeps one slot empty. When is it full?", "(rear + 1) % n == front", ["front == rear", "rear == n - 1", "front == 0"], "front == rear is the empty condition, so full is one step behind."),
 ("Queues", "A queue built from two stacks has amortized dequeue cost of:", "O(1)", ["O(n)", "O(log n)", "O(n^2)"], "Each element moves between the stacks at most once."),
 ("Queues", "A deque (double-ended queue) allows:", "Insertion and deletion at both ends", ["Insertion and deletion only at the rear", "Removal only in priority order", "Only random access by index"], "That is the definition of a deque."),
 ("Trees", "An inorder traversal of a binary search tree visits the keys in:", "Ascending sorted order", ["Descending order", "Level order", "Random order"], "Left subtree, node, right subtree follows the BST ordering."),
 ("Trees", "With the root at height 0, the maximum number of nodes in a binary tree of height h is:", "2^(h+1) - 1", ["2^h", "2h + 1", "h^2"], "Level i has at most 2^i nodes; sum from 0 to h."),
 ("Trees", "A binary tree with n nodes has how many null child pointers?", "n + 1", ["n - 1", "n", "2n"], "2n pointers in total, n - 1 of them are edges."),
 ("Trees", "Preorder is A B D E C F and inorder is D B E A F C. What is the postorder?", "D E B F C A", ["D B E F C A", "E D B C F A", "D E F B C A"], "Root A; left subtree B(D, E); right subtree C with left child F."),
 ("Trees", "What is the worst-case search time in an unbalanced binary search tree with n nodes?", "O(n)", ["O(1)", "O(log n)", "O(n log n)"], "Inserting sorted keys produces a chain."),
 ("Trees", "When deleting a BST node that has two children, it is replaced by:", "Its inorder successor (or predecessor)", ["Its parent", "Always its left child", "The root"], "The successor keeps the BST ordering intact."),
 ("AVL Trees", "Which balance factors are allowed in an AVL tree?", "-1, 0 and 1", ["0 and 1 only", "-2 to 2", "Any integer"], "Subtree heights may differ by at most one."),
 ("AVL Trees", "An insertion into the left subtree of a node's left child (left-left case) is fixed by:", "A single right rotation", ["A single left rotation", "A left-right double rotation", "No rotation"], "LL imbalance is corrected with one right rotation."),
 ("AVL Trees", "The height of an AVL tree with n nodes is:", "O(log n)", ["O(n)", "O(sqrt n)", "O(1)"], "Balance keeps the height logarithmic."),
 ("Heaps", "In a binary heap stored in a 0-indexed array, the children of index i are at:", "2i + 1 and 2i + 2", ["2i and 2i + 1", "i + 1 and i + 2", "i / 2 and i / 2 + 1"], "2i and 2i + 1 is the 1-indexed formula."),
 ("Heaps", "Building a binary heap from n elements bottom-up (heapify) takes:", "O(n)", ["O(n log n)", "O(log n)", "O(n^2)"], "Most nodes are near the leaves and sift down only a little."),
 ("Heaps", "Extracting the minimum from a binary min-heap takes:", "O(log n)", ["O(1)", "O(n)", "O(n log n)"], "The last element moves to the root and sifts down the height of the tree."),
 ("Heaps", "Which structure is the usual choice for implementing a priority queue?", "A binary heap", ["A stack", "A singly linked list kept unsorted", "A circular queue"], "It gives O(log n) insert and extract."),
 ("Hashing", "Linear probing in open addressing suffers mainly from:", "Primary clustering", ["Having no collisions", "Needing unlimited memory", "Stack overflow"], "Occupied slots form long runs that keep growing."),
 ("Hashing", "Separate chaining resolves collisions by:", "Keeping colliding keys in a list at the same slot", ["Probing the next free slot", "Rehashing on every insert", "Discarding the new key"], "Each bucket holds a chain of entries."),
 ("Hashing", "With chaining and load factor alpha, the average successful search time is:", "O(1 + alpha)", ["O(n)", "O(log n)", "O(alpha^2 * n)"], "Hashing is O(1) plus scanning a chain of expected length alpha."),
 ("Graphs", "BFS on an unweighted graph finds:", "Shortest paths in number of edges from the source", ["A minimum spanning tree", "A topological order of a cyclic graph", "Strongly connected components"], "BFS explores in layers of increasing distance."),
 ("Graphs", "BFS or DFS on a graph stored as adjacency lists takes:", "O(V + E)", ["O(V^2)", "O(E log V)", "O(V * E)"], "Each vertex and each edge is processed a constant number of times."),
 ("Graphs", "Dijkstra's algorithm can give wrong answers when the graph has:", "Negative edge weights", ["Undirected edges", "Zero-weight edges", "Disconnected parts"], "It assumes a settled vertex's distance never decreases."),
 ("Graphs", "A topological sort exists only for:", "A directed acyclic graph", ["Any undirected graph", "A complete graph", "A graph with a negative cycle"], "A cycle makes a linear ordering impossible."),
 ("Graphs", "Kruskal's algorithm detects cycles efficiently using:", "Union-find (disjoint set)", ["A stack", "A trie", "A queue"], "An edge is skipped if both ends are already in the same set."),
 ("Graphs", "A minimum spanning tree of a connected graph with V vertices has how many edges?", "V - 1", ["V", "E - 1", "V + 1"], "Any spanning tree on V vertices has V - 1 edges."),
 ("Graphs", "How much space does an adjacency matrix need?", "O(V^2)", ["O(V + E)", "O(E)", "O(V log V)"], "It stores a cell for every pair of vertices."),
 ("Sorting", "Which of these sorting algorithms is stable?", "Merge sort", ["Heap sort", "Selection sort", "Quick sort (standard partition)"], "Merging takes from the left half on ties, keeping equal keys in order."),
 ("Sorting", "Quicksort that always picks the last element as pivot is run on an already sorted array of n elements. Roughly how many comparisons does it make?", "About n^2 / 2", ["About n log n", "About n", "About 2n"], "Each partition removes only the pivot, giving (n-1) + (n-2) + ... + 1 comparisons."),
 ("Sorting", "How much extra space does merge sort on an array use?", "O(n)", ["O(1)", "O(log n)", "O(n^2)"], "Merging needs a temporary array."),
 ("Sorting", "What is the best-case time of insertion sort, on already sorted input?", "O(n)", ["O(n log n)", "O(n^2)", "O(1)"], "Each element is compared once and stays in place."),
 ("Sorting", "What is the lower bound for any comparison-based sort in the worst case?", "Omega(n log n)", ["Omega(n)", "Omega(n^2)", "Omega(log n)"], "A decision tree with n! leaves has height at least log(n!)."),
 ("Sorting", "Counting sort on n keys in the range 0..k runs in:", "O(n + k)", ["O(n log n)", "O(n * k)", "O(k log n)"], "One pass to count and one pass over the k counts."),
 ("Searching", "Why is binary search a poor fit for a sorted singly linked list?", "Reaching the middle element takes O(n) time", ["Linked lists cannot be sorted", "Comparing list nodes is slower than comparing array items", "Linked lists cannot hold duplicate values"], "Without random access, each halving step has to walk the list."),
 ("Searching", "About how many comparisons does binary search need at most for 1000 sorted elements?", "10", ["100", "500", "1000"], "2^10 = 1024 covers 1000 elements."),
 ("Dynamic Programming", "What is the time complexity of computing the n-th Fibonacci number with memoization?", "O(n)", ["O(2^n)", "O(n^2)", "O(log n)"], "Each value from 0 to n is computed once."),
 ("Dynamic Programming", "0/1 knapsack with n items and capacity W, solved by DP, takes:", "O(n * W)", ["O(n log W)", "O(W)", "O(n)"], "The table has n * W cells, each filled in O(1)."),
 ("Dynamic Programming", "Which of these gains nothing from memoization, because its subproblems never repeat?", "Merge sort", ["Recursive Fibonacci", "Counting ways to climb n stairs", "Longest common subsequence"], "Merge sort splits into disjoint halves, so no subproblem is solved twice."),
 ("Dynamic Programming", "What is the length of the longest common subsequence of ABCBDAB and BDCABA?", "4", ["3", "5", "6"], "For example BCBA is common, and no common subsequence of length 5 exists."),
 ("Recursion", "Solve the recurrence T(n) = 2T(n/2) + O(n).", "O(n log n)", ["O(n)", "O(n^2)", "O(log n)"], "Master theorem case 2, as in merge sort."),
 ("Recursion", "How many moves does Tower of Hanoi need for n disks?", "2^n - 1", ["2^n", "n^2", "2n - 1"], "T(n) = 2T(n - 1) + 1 with T(1) = 1."),
 ("Greedy", "The greedy activity-selection algorithm first sorts activities by:", "Finish time", ["Start time", "Duration", "The order they were given"], "Picking the earliest finish leaves the most room for others."),
 ("Union-Find", "With path compression and union by rank, each union-find operation takes amortized:", "O(alpha(n)), the inverse Ackermann function", ["O(log n)", "O(n)", "Exactly O(1) in the worst case"], "This is nearly constant for all practical n."),
 ("Tries", "Searching for a word of length m in a trie takes:", "O(m)", ["O(n), n = number of words", "O(log n)", "O(n * m)"], "One node step per character, independent of how many words are stored."),
 ("Bit Manipulation", "For a positive integer x, what does x & (x - 1) do?", "Clears the lowest set bit", ["Sets the lowest bit", "Doubles x", "Negates x"], "x - 1 flips the lowest set bit and the zeros below it."),
 ("Complexity", "What is the time complexity of: for i in 1..n: for j in 1..i: constant work?", "O(n^2)", ["O(n)", "O(n log n)", "O(2^n)"], "The inner loop runs 1 + 2 + ... + n = n(n + 1)/2 times."),
]

assert len(Q) == 60
random.seed(2026)
letters = list("ABCD" * 15)
random.shuffle(letters)

out = []
for (topic, q, right, wrong, why), L in zip(Q, letters):
    opts = wrong[:]
    random.shuffle(opts)
    opts.insert("ABCD".index(L), right)
    text = q + "\n" + "\n".join(f"{l}. {o}" for l, o in zip("ABCD", opts)) + "\n\nWhich option is correct? Explain briefly."
    out.append({"source": "fresh", "kind": "mcq", "topic": topic,
                "messages": [{"role": "user", "content": text}],
                "reference": f"The correct answer is {L}. {why}", "answer": L})

path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fresh_mcq.jsonl")
with open(path, "w", encoding="utf-8") as f:
    for r in out:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
from collections import Counter
print(len(out), "questions | answer letters:", dict(sorted(Counter(r["answer"] for r in out).items())),
      "| topics:", len({r["topic"] for r in out}))
