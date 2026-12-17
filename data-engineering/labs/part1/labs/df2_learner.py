"""Common learner controls for the four Volume 2 notebooks."""
class LearnerLab:
    ranges = {1: range(1, 6), 2: range(6, 13), 3: range(13, 19), 4: range(19, 23)}

    def __init__(self, *, part, session, p2=None, p3=None, p4=None):
        self.part, self.session = part, session
        self.p2, self.p3, self.p4 = p2, p3, p4
        self.completed = set()
        self.failed = False

    def run(self, ch):
        """Run the next chapter and its scheduled assertions; stop on failure."""
        remaining = [n for n in self.ranges[self.part] if n not in self.completed]
        if self.failed:
            raise RuntimeError('A previous chapter failed. Start a fresh run and replay.')
        if not remaining or ch != remaining[0]:
            raise ValueError(f'Run this part in order. Next chapter: {remaining[0] if remaining else "none"}')
        try:
            if self.part == 1:
                self.session.sql(ch, gate=True)
            elif self.part == 2:
                self.p2.sql(ch)
                if ch == 7:
                    self.p2.gate('06-07')
                    self.p2.spark_06_after_sql()
                elif ch == 8:
                    self.p2.compare('08')
                elif ch == 12:
                    self.p2.gate('09-10')
                    self.p2.gate('11-12')
                    self.p2.compare('09-12')
            elif self.part == 3:
                self.p3.gates(ch)
            else:
                self.p4.gates(ch)
        except BaseException:
            self.failed = True
            raise
        self.completed.add(ch)
        print(f'PASS: Chapter {ch:02d} lab completed (see notebook for grouped gates).')

    def check(self, ch):
        """Report successful completion in this run; no SQL or Spark is rerun."""
        if ch not in self.completed:
            raise RuntimeError(f'Chapter {ch:02d} has not completed in this run.')
        print(f'PASS: Chapter {ch:02d} completion recorded.')

    def query(self, sql):
        """Execute SQL as the restricted learner role on the disposable fixture."""
        return self.session.query(sql)

    def large_profile(self):
        """Run the optional large Chapter 17 Spark measurement after the small lab."""
        if self.part != 3 or 17 not in self.completed:
            raise RuntimeError('Complete the small Chapter 17 lab in Part III first.')
        return self.p3.large_profile()
