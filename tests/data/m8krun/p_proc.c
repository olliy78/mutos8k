/* plan 72: fork, exec, wait, pipes, arguments and environment; no process numbers are printed */
#include <stdio.h>
extern int errno;
extern char **environ;
char buf[4096];

status(pid)
{
	int r, s;

	s = 0;
	while ((r = wait(&s)) != pid && r != -1)
		;
	if (r == -1)
		printf(" wait e%d", errno);
	else
		printf(" st %o", s);
}

main(argc, argv)
char **argv;
{
	int p[2], i, n, pid, s, x;
	long total;
	char *av[5], *ev[3];

	if (argc > 1 && strcmp(argv[1], "child") == 0) {
		printf("child argc %d", argc);
		for (i = 0; i < argc; i++)
			printf(" <%s>", argv[i]);
		for (i = 0; environ[i]; i++)
			printf(" {%s}", environ[i]);
		printf("\n");
		exit(argc);
	}
	x = 1;
	if ((pid = fork()) == 0) {
		x = 2;
		printf("in child x %d\n", x);
		exit(7);
	}
	status(pid);
	printf(" x %d parent %d\n", x, pid > 0);
	if ((pid = fork()) == 0)
		_exit(255);
	status(pid);
	i = wait(&s);
	printf(" none %d e%d\n", i, errno);
	fflush(stdout);

	printf("pipe %d", pipe(p));
	printf(" fds %d %d\n", p[0], p[1]);
	fflush(stdout);
	if ((pid = fork()) == 0) {
		close(p[0]);
		for (i = 0; i < 200; i++) {
			for (n = 0; n < 100; n++)
				buf[n] = 'a' + i % 26;
			write(p[1], buf, 100);
		}
		exit(0);
	}
	close(p[1]);
	total = 0;
	x = 0;
	while ((n = read(p[0], buf, sizeof buf)) > 0) {
		total += n;
		for (i = 0; i < n; i++)
			x += buf[i];
	}
	printf("got %ld sum %d end %d", total, x, n);
	status(pid);
	printf("\n");
	close(p[0]);

	signal(13, 1);
	pipe(p);
	close(p[0]);
	n = write(p[1], "x", 1);
	printf("broken %d e%d\n", n, errno);
	close(p[1]);
	signal(13, 0);
	fflush(stdout);
	if ((pid = fork()) == 0) {
		pipe(p);
		close(p[0]);
		write(p[1], "x", 1);
		exit(0);
	}
	status(pid);
	printf("\n");
	fflush(stdout);

	if ((pid = fork()) == 0) {
		execl("self", "self", "child", "a b", "", "last", 0);
		printf("exec failed e%d\n", errno);
		exit(1);
	}
	status(pid);
	printf("\n");
	fflush(stdout);
	av[0] = "other";
	av[1] = "child";
	av[2] = 0;
	ev[0] = "A=1";
	ev[1] = "B=two words";
	ev[2] = 0;
	if ((pid = fork()) == 0) {
		execve("self", av, ev);
		exit(1);
	}
	status(pid);
	printf("\n");

	i = execl("nix", "nix", 0);
	printf("noent %d e%d\n", i, errno);
	i = creat("script", 0755);
	write(i, "echo from script\n", 17);
	close(i);
	i = execl("script", "script", 0);
	printf("noexec %d e%d\n", i, errno);
	i = execl(".", ".", 0);
	printf("dir %d e%d\n", i, errno);
	chmod("script", 0644);
	i = execl("script", "script", 0);
	printf("nox %d e%d\n", i, errno);
	for (i = 0; i < 4095; i++)
		buf[i] = 'z';
	buf[4095] = 0;
	av[1] = buf;
	av[2] = buf + 3000;
	av[3] = 0;
	i = execve("self", av, ev);
	printf("2big %d e%d\n", i, errno);
	unlink("script");
	exit(0);
}
