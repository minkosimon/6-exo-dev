/*
* The MIT License Hello World Example in C
*/
#include <linux/module.h>
#include <linux/init.h>
#include <linux/printk.h>

static int __init hello_init(void)
{
    pr_info("Hello, World! Module Loaded.\n");
    return 0;
}

static void __exit hello_exit(void)
{
    pr_info("Hello, World! Module Unloaded.\n");
}

module_init(hello_init);
module_exit(hello_exit);

MODULE_LICENSE("GPL");
MODULE_AUTHOR("Simon Minko");
MODULE_DESCRIPTION("A simple Hello World Linux kernel module");
MODULE_VERSION("1.0");